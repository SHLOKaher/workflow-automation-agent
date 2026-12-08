import time
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from backend.app.errors import AppError
from backend.schemas.models import ExceptionItem, RuleDefinition, StatusReport, ToolTraceItem
from backend.tools.registry import execute_tool


TraceCallback = Optional[Callable[[str, dict[str, Any]], None]]


def _emit(cb: TraceCallback, event_type: str, payload: dict[str, Any]) -> None:
    if cb is not None:
        cb(event_type, payload)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_deterministic_agent(
    file_id: str,
    rules: list[RuleDefinition],
    sheet_name: Optional[str] = None,
    upload_dir: Optional[str] = None,
    on_event: TraceCallback = None,
    existing_trace: Optional[list[ToolTraceItem]] = None,
    reason_warning: Optional[str] = None,
) -> tuple[StatusReport, list[ToolTraceItem], list[str]]:
    """
    Executes the deterministic 3-tool pipeline (read_spreadsheet -> detect_exceptions -> write_status_note)
    and returns a Pydantic-validated StatusReport, full ToolTraceItem list, and warnings.
    Used in Demo Mode and as graceful fallback when the LLM is unavailable or invalid.
    """
    trace: list[ToolTraceItem] = list(existing_trace or [])
    warnings: list[str] = []
    if reason_warning:
        warnings.append(reason_warning)

    step = len(trace) + 1

    # 1. read_spreadsheet
    read_args: dict[str, Any] = {"file_id": file_id}
    if sheet_name:
        read_args["sheet_name"] = sheet_name

    _emit(on_event, "tool_start", {"step": step, "tool_name": "read_spreadsheet", "arguments": read_args})
    t0 = time.perf_counter()
    read_res, read_err = execute_tool("read_spreadsheet", read_args, upload_dir=upload_dir)
    dur = round((time.perf_counter() - t0) * 1000, 2)
    item1 = ToolTraceItem(
        step=step,
        tool_name="read_spreadsheet",
        arguments=read_args,
        result=read_res,
        duration_ms=dur,
        status="error" if read_err else "success",
        timestamp=_now_iso(),
    )
    trace.append(item1)
    _emit(on_event, "tool_end", item1.model_dump())

    if read_err:
        raise AppError(
            code=read_res.get("code", "READ_FAILED"),
            message=read_res.get("message", "Failed to read spreadsheet."),
            details=read_res.get("details"),
            status_code=400,
        )

    warnings.extend(read_res.get("parse_warnings") or [])
    step += 1

    # 2. detect_exceptions
    detect_args: dict[str, Any] = {
        "file_id": file_id,
        "rules": [r.model_dump() for r in rules],
    }
    if sheet_name:
        detect_args["sheet_name"] = sheet_name

    _emit(on_event, "tool_start", {"step": step, "tool_name": "detect_exceptions", "arguments": detect_args})
    t0 = time.perf_counter()
    detect_res, detect_err = execute_tool("detect_exceptions", detect_args, upload_dir=upload_dir)
    dur = round((time.perf_counter() - t0) * 1000, 2)
    item2 = ToolTraceItem(
        step=step,
        tool_name="detect_exceptions",
        arguments=detect_args,
        result=detect_res,
        duration_ms=dur,
        status="error" if detect_err else "success",
        timestamp=_now_iso(),
    )
    trace.append(item2)
    _emit(on_event, "tool_end", item2.model_dump())

    if detect_err:
        raise AppError(
            code=detect_res.get("code", "DETECT_FAILED"),
            message=detect_res.get("message", "Failed to detect exceptions."),
            details=detect_res.get("details"),
            status_code=422,
        )

    for w in detect_res.get("parse_warnings") or []:
        if w not in warnings:
            warnings.append(w)
    step += 1

    # 3. write_status_note
    note_args = {
        "summary_inputs": {
            "filename": read_res.get("filename"),
            "total_rows": detect_res.get("total_rows", 0),
            "exceptions_count": detect_res.get("exceptions_count", 0),
            "exceptions": detect_res.get("exceptions", []),
            "parse_warnings": warnings,
        }
    }
    _emit(on_event, "tool_start", {"step": step, "tool_name": "write_status_note", "arguments": note_args})
    t0 = time.perf_counter()
    note_res, note_err = execute_tool("write_status_note", note_args, upload_dir=upload_dir)
    dur = round((time.perf_counter() - t0) * 1000, 2)
    item3 = ToolTraceItem(
        step=step,
        tool_name="write_status_note",
        arguments=note_args,
        result=note_res,
        duration_ms=dur,
        status="error" if note_err else "success",
        timestamp=_now_iso(),
    )
    trace.append(item3)
    _emit(on_event, "tool_end", item3.model_dump())

    exceptions = [ExceptionItem(**e) for e in detect_res.get("exceptions", [])]
    report = StatusReport(
        overall_status=note_res["overall_status"],
        total_rows=detect_res["total_rows"],
        exceptions_count=len(exceptions),
        exceptions=exceptions,
        status_note=note_res["status_note"],
        recommended_actions=note_res.get("recommended_actions", []),
    )
    return report, trace, warnings
