from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.agent.orchestrator import WorkflowAgent
from backend.app.config import Settings
from backend.app.errors import FileValidationError
from backend.app.main import app
from backend.app.storage import save_uploaded_bytes
from backend.schemas.models import RuleDefinition


client = TestClient(app)


def test_health_endpoint():
    with TestClient(app) as c:
        resp = c.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "model_name" in data


def test_upload_unsupported_file_type():
    resp = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == "UNSUPPORTED_FILE_TYPE"
    assert "details" in body


def test_upload_empty_file():
    resp = client.post(
        "/api/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "EMPTY_FILE"


def test_upload_corrupt_xlsx():
    resp = client.post(
        "/api/upload",
        files={"file": ("broken.xlsx", b"this is not a real zip xlsx file", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "CORRUPT_FILE"


def test_file_too_large_rejected(tmp_path: Path):
    try:
        save_uploaded_bytes(
            filename="big.csv",
            content=b"a" * 2048,
            upload_dir=str(tmp_path),
            max_bytes=1024,
        )
        assert False, "Expected FileValidationError"
    except FileValidationError as exc:
        assert exc.code == "FILE_TOO_LARGE"
        assert exc.status_code == 413


def test_rate_limit_429_exponential_backoff_then_fallback(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("backend.agent.orchestrator.time.sleep", lambda _: None)
    meta = save_uploaded_bytes(
        filename="rate.csv",
        content=b"invoice_id,amount\nINV-1,15000\n",
        upload_dir=str(tmp_path),
    )

    class _RateLimitModels:
        def __init__(self):
            self.attempts = 0

        def generate_content(self, **kwargs):
            self.attempts += 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED: Rate limit exceeded")

    fake_client = SimpleNamespace(models=_RateLimitModels())
    settings = Settings(gemini_api_key="test-key", demo_mode=False, upload_dir=str(tmp_path))
    agent = WorkflowAgent(settings=settings, client=fake_client)

    report, trace, warnings, mode = agent.run(
        file_id=meta.file_id,
        rules=[RuleDefinition(column="amount", operator="gt", value=10000, severity="high")],
        upload_dir=str(tmp_path),
    )

    assert fake_client.models.attempts == 3  # retried 3 times with backoff before fallback
    assert mode == "fallback"
    assert report.exceptions_count == 1
    assert any("429" in w for w in warnings)


def test_max_iterations_guard(tmp_path: Path):
    meta = save_uploaded_bytes(
        filename="loop.csv",
        content=b"invoice_id,amount\nINV-1,500\n",
        upload_dir=str(tmp_path),
    )

    class _LoopModels:
        def generate_content(self, **kwargs):
            # Always requests read_spreadsheet without ever stopping
            return SimpleNamespace(
                text="",
                function_calls=[SimpleNamespace(name="read_spreadsheet", args={"file_id": meta.file_id})],
                candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=[]))],
            )

    settings = Settings(
        gemini_api_key="test-key",
        demo_mode=False,
        max_agent_iterations=3,
        upload_dir=str(tmp_path),
    )
    agent = WorkflowAgent(settings=settings, client=SimpleNamespace(models=_LoopModels()))
    report, trace, warnings, mode = agent.run(
        file_id=meta.file_id,
        rules=[],
        upload_dir=str(tmp_path),
    )

    assert any("max tool-loop iteration limit" in w.lower() for w in warnings)
    assert mode == "fallback"
    assert report.total_rows == 1


def test_end_to_end_demo_run_and_exports(tmp_path: Path):
    # Upload valid CSV via API
    csv_bytes = b"invoice_id,vendor,amount,due_date,status\nINV-1,Acme,14000,2026-12-30,Pending\nINV-2,Beta,200,2026-12-30,Approved\n"
    up = client.post("/api/upload", files={"file": ("api_test.csv", csv_bytes, "text/csv")})
    assert up.status_code == 200
    file_id = up.json()["file_id"]

    # Run in demo mode
    run_resp = client.post("/api/run", json={"file_id": file_id, "rules": [], "demo_mode": True})
    assert run_resp.status_code == 200
    run_id = run_resp.json()["run_id"]

    # Poll briefly or stream until complete
    import time
    detail = None
    for _ in range(30):
        r = client.get(f"/api/runs/{run_id}")
        assert r.status_code == 200
        if r.json()["status"] == "completed":
            detail = r.json()
            break
        time.sleep(0.1)

    assert detail is not None
    assert detail["report"]["exceptions_count"] == 1
    assert len(detail["trace"]) == 3

    # Test exports (json, csv, pdf)
    for fmt, expected_ct in [("json", "application/json"), ("csv", "text/csv"), ("pdf", "application/pdf")]:
        exp = client.get(f"/api/runs/{run_id}/export?format={fmt}")
        assert exp.status_code == 200
        assert expected_ct in exp.headers["content-type"]
        assert len(exp.content) > 50

    # Test single run delete cleanup
    del_resp = client.delete(f"/api/runs/{run_id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"
    assert client.get(f"/api/runs/{run_id}").status_code == 404
