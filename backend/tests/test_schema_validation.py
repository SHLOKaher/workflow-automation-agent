import json
from pathlib import Path
from types import SimpleNamespace

from backend.agent.orchestrator import WorkflowAgent
from backend.app.config import Settings
from backend.app.storage import save_uploaded_bytes
from backend.schemas.models import RuleDefinition, StatusReport


class _FakeFunctionCall:
    def __init__(self, name: str, args: dict):
        self.name = name
        self.args = args


class _FakeResponse:
    def __init__(self, text: str = "", function_calls=None):
        self.text = text
        self.function_calls = function_calls or []
        self.candidates = [SimpleNamespace(content=SimpleNamespace(role="model", parts=[]))]


class _SequenceModels:
    def __init__(self, responses: list[_FakeResponse]):
        self._responses = list(responses)
        self.calls = 0

    def generate_content(self, **kwargs):
        self.calls += 1
        if not self._responses:
            raise RuntimeError("No more fake responses")
        return self._responses.pop(0)


class _FakeClient:
    def __init__(self, responses: list[_FakeResponse]):
        self.models = _SequenceModels(responses)


def _make_sample_csv(tmp_path: Path) -> str:
    csv_data = (
        "invoice_id,vendor,amount,due_date,status\n"
        "INV-1,Acme,15000,2026-12-30,Approved\n"
        "INV-2,Beta,500,2026-12-30,Approved\n"
    )
    meta = save_uploaded_bytes("invoices.csv", csv_data.encode("utf-8"), upload_dir=str(tmp_path))
    return meta.file_id


def test_agent_tool_loop_and_structured_retry_succeeds(tmp_path: Path):
    file_id = _make_sample_csv(tmp_path)
    valid_report = StatusReport(
        overall_status="amber",
        total_rows=2,
        exceptions_count=1,
        exceptions=[
            {
                "row": 1,
                "column": "amount",
                "rule": "amount gt 10000",
                "severity": "high",
                "explanation": "Value 15000 exceeds 10000.",
            }
        ],
        status_note="Audit inspected 2 rows in invoices.csv and flagged 1 high-severity amount exception. Please review row 1 before processing.",
        recommended_actions=["Approve or adjust invoice INV-1."],
    ).model_dump_json()

    fake_responses = [
        # Iteration 1: call read_spreadsheet
        _FakeResponse(function_calls=[_FakeFunctionCall("read_spreadsheet", {"file_id": file_id})]),
        # Iteration 2: call detect_exceptions
        _FakeResponse(
            function_calls=[
                _FakeFunctionCall(
                    "detect_exceptions",
                    {"file_id": file_id, "rules": [{"column": "amount", "operator": "gt", "value": 10000, "severity": "high"}]},
                )
            ]
        ),
        # Iteration 3: call write_status_note
        _FakeResponse(
            function_calls=[
                _FakeFunctionCall(
                    "write_status_note",
                    {"summary_inputs": {"filename": "invoices.csv", "total_rows": 2, "exceptions_count": 1}},
                )
            ]
        ),
        # Iteration 4: stop tool calling
        _FakeResponse(text="Done calling tools."),
        # Structured attempt 1: invalid JSON -> triggers retry
        _FakeResponse(text="{invalid json"),
        # Structured attempt 2: valid Pydantic StatusReport
        _FakeResponse(text=valid_report),
    ]

    settings = Settings(gemini_api_key="test-key", demo_mode=False, upload_dir=str(tmp_path))
    agent = WorkflowAgent(settings=settings, client=_FakeClient(fake_responses))
    report, trace, warnings, mode = agent.run(
        file_id=file_id,
        rules=[RuleDefinition(column="amount", operator="gt", value=10000, severity="high")],
        upload_dir=str(tmp_path),
    )

    assert mode == "gemini"
    assert len(trace) == 3
    assert [t.tool_name for t in trace] == ["read_spreadsheet", "detect_exceptions", "write_status_note"]
    assert report.overall_status == "amber"
    assert report.exceptions_count == 1
    assert warnings == []


def test_agent_falls_back_after_3_invalid_structured_outputs(tmp_path: Path):
    file_id = _make_sample_csv(tmp_path)
    fake_responses = [
        _FakeResponse(function_calls=[_FakeFunctionCall("read_spreadsheet", {"file_id": file_id})]),
        _FakeResponse(
            function_calls=[
                _FakeFunctionCall(
                    "detect_exceptions",
                    {"file_id": file_id, "rules": [{"column": "amount", "operator": "gt", "value": 10000, "severity": "high"}]},
                )
            ]
        ),
        _FakeResponse(text="Finished tools."),
        # 3 consecutive invalid structured outputs
        _FakeResponse(text='{"overall_status": "purple"}'),
        _FakeResponse(text="not json at all"),
        _FakeResponse(text='{"overall_status": "green"}'),
    ]

    settings = Settings(gemini_api_key="test-key", demo_mode=False, upload_dir=str(tmp_path))
    agent = WorkflowAgent(settings=settings, client=_FakeClient(fake_responses))
    report, trace, warnings, mode = agent.run(
        file_id=file_id,
        rules=[RuleDefinition(column="amount", operator="gt", value=10000, severity="high")],
        upload_dir=str(tmp_path),
    )

    assert mode == "fallback"
    assert report.total_rows == 2
    assert report.exceptions_count == 1
    assert any("fallback" in w.lower() for w in warnings)
    assert any(t.tool_name == "write_status_note" for t in trace)


def test_agent_handles_unknown_tool_and_self_corrects(tmp_path: Path):
    file_id = _make_sample_csv(tmp_path)
    valid_report = StatusReport(
        overall_status="green",
        total_rows=2,
        exceptions_count=0,
        exceptions=[],
        status_note="Automated check completed on 2 rows with zero violations found. Dataset is clean and ready for processing.",
        recommended_actions=["Proceed with processing."],
    ).model_dump_json()

    fake_responses = [
        # Unknown tool first -> execute_tool returns error so model self-corrects
        _FakeResponse(function_calls=[_FakeFunctionCall("nonexistent_tool", {"foo": "bar"})]),
        _FakeResponse(function_calls=[_FakeFunctionCall("read_spreadsheet", {"file_id": file_id})]),
        _FakeResponse(function_calls=[_FakeFunctionCall("detect_exceptions", {"file_id": file_id, "rules": []})]),
        _FakeResponse(text="Done."),
        _FakeResponse(text=valid_report),
    ]

    settings = Settings(gemini_api_key="test-key", demo_mode=False, upload_dir=str(tmp_path))
    agent = WorkflowAgent(settings=settings, client=_FakeClient(fake_responses))
    report, trace, _, mode = agent.run(file_id=file_id, rules=[], upload_dir=str(tmp_path))

    assert mode == "gemini"
    assert trace[0].tool_name == "nonexistent_tool"
    assert trace[0].status == "error"
    assert trace[0].result["code"] == "UNKNOWN_TOOL"
    assert report.overall_status == "green"
