import asyncio
import json
import logging
import queue
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncGenerator

from fastapi import FastAPI, File, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse

from backend.agent.orchestrator import WorkflowAgent
from backend.app.config import get_settings
from backend.app.database import clear_runs, delete_run, get_run, init_db, list_runs, save_run
from backend.app.errors import AppError, ResourceNotFoundError
from backend.app.exports import export_run_csv, export_run_json, export_run_pdf
from backend.app.logging_config import get_logger, log_event, setup_logging
from backend.app.storage import get_stored_file, save_uploaded_bytes
from backend.schemas.models import (
    ErrorResponse,
    RuleDefinition,
    RunDetailResponse,
    RunRequest,
    RunSummaryItem,
    UploadPreviewResponse,
)
from backend.tools.spreadsheet import (
    _df_to_records,
    load_dataframe,
    parse_rule,
    suggest_default_rules,
)

logger = get_logger(__name__)

# In-memory live SSE event queues per active run_id
_RUN_EVENT_QUEUES: dict[str, queue.Queue[dict[str, Any]]] = {}
_RUN_EVENT_HISTORY: dict[str, list[dict[str, Any]]] = {}
_RUN_LOCK = threading.Lock()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    setup_logging(settings.log_level)
    init_db(settings.database_path)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    log_event(
        logger,
        logging.INFO,
        "Workflow Automation Agent backend started",
        model=settings.gemini_model,
        demo_mode=settings.demo_mode or not settings.has_valid_api_key,
    )
    yield


app = FastAPI(
    title="Workflow Automation Agent API",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    log_event(logger, logging.WARNING, exc.message, code=exc.code, details=exc.details)
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    err = ErrorResponse(
        code="VALIDATION_ERROR",
        message="Invalid request payload.",
        details=exc.errors(),
    )
    return JSONResponse(status_code=422, content=err.model_dump())


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    log_event(logger, logging.ERROR, "Unhandled server error", error=str(exc))
    err = ErrorResponse(
        code="INTERNAL_ERROR",
        message="An unexpected server error occurred. Please try again.",
        details={"type": type(exc).__name__},
    )
    return JSONResponse(status_code=500, content=err.model_dump())


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "status": "ok",
        "gemini_configured": cfg.has_valid_api_key,
        "demo_mode_default": cfg.demo_mode or not cfg.has_valid_api_key,
        "model_name": cfg.gemini_model,
        "max_upload_mb": cfg.max_upload_mb,
        "max_agent_iterations": cfg.max_agent_iterations,
    }


@app.get("/api/samples")
def list_samples() -> dict[str, Any]:
    cfg = get_settings()
    sample_dir = Path(cfg.sample_data_dir)
    items: list[dict[str, Any]] = []
    if sample_dir.exists():
        for p in sorted(sample_dir.iterdir()):
            if p.suffix.lower() in {".csv", ".xlsx"}:
                items.append(
                    {
                        "filename": p.name,
                        "size_bytes": p.stat().st_size,
                        "file_type": p.suffix.lstrip(".").lower(),
                    }
                )
    return {"samples": items}


def _build_upload_preview(file_id: str, sheet_name: str | None = None) -> UploadPreviewResponse:
    cfg = get_settings()
    meta = get_stored_file(file_id, upload_dir=cfg.upload_dir)
    df, info = load_dataframe(file_id, sheet_name=sheet_name, upload_dir=cfg.upload_dir)
    preview_rows = _df_to_records(df, max_rows=25)
    dtypes = {str(col): str(dtype) for col, dtype in df.dtypes.items()}
    suggested = suggest_default_rules(df)
    return UploadPreviewResponse(
        file_id=meta.file_id,
        filename=meta.filename,
        file_type=meta.file_type,
        size_bytes=meta.size_bytes,
        sheet_names=info["sheet_names"],
        active_sheet=info["active_sheet"],
        columns=list(df.columns),
        dtypes=dtypes,
        total_rows=int(len(df)),
        preview_rows=preview_rows,
        warnings=info["parse_warnings"],
        suggested_rules=suggested,
    )


@app.post("/api/upload", response_model=UploadPreviewResponse)
async def upload_spreadsheet(
    file: UploadFile = File(...),
    sheet_name: str | None = Query(default=None),
) -> UploadPreviewResponse:
    cfg = get_settings()
    content = await file.read()
    meta = save_uploaded_bytes(
        filename=file.filename or "upload.csv",
        content=content,
        upload_dir=cfg.upload_dir,
        max_bytes=cfg.max_upload_bytes,
    )
    try:
        return _build_upload_preview(meta.file_id, sheet_name=sheet_name)
    except AppError:
        # Remove unusable file if parsing fails completely
        meta.path.unlink(missing_ok=True)
        raise


@app.post("/api/samples/{sample_name}/load", response_model=UploadPreviewResponse)
def load_sample_spreadsheet(sample_name: str) -> UploadPreviewResponse:
    cfg = get_settings()
    safe_name = Path(sample_name).name
    sample_path = Path(cfg.sample_data_dir) / safe_name
    if not sample_path.exists():
        raise ResourceNotFoundError(
            code="SAMPLE_NOT_FOUND",
            message=f"Sample dataset '{safe_name}' was not found.",
            details={"sample_name": safe_name},
        )
    content = sample_path.read_bytes()
    meta = save_uploaded_bytes(
        filename=sample_path.name,
        content=content,
        upload_dir=cfg.upload_dir,
        max_bytes=cfg.max_upload_bytes,
    )
    return _build_upload_preview(meta.file_id)


def _push_sse_event(run_id: str, event_type: str, data: dict[str, Any]) -> None:
    payload = {"event": event_type, "data": data}
    with _RUN_LOCK:
        _RUN_EVENT_HISTORY.setdefault(run_id, []).append(payload)
        q = _RUN_EVENT_QUEUES.get(run_id)
        if q is not None:
            q.put(payload)


def _execute_run_worker(
    run_id: str,
    req: RunRequest,
    resolved_rules: list[RuleDefinition],
    filename: str,
    preview_rows: list[dict[str, Any]],
    columns: list[str],
    created_at: str,
) -> None:
    cfg = get_settings()
    agent = WorkflowAgent(settings=cfg)

    def on_event(event_type: str, payload: dict[str, Any]) -> None:
        _push_sse_event(run_id, event_type, payload)

    try:
        report, trace, warnings, mode = agent.run(
            file_id=req.file_id,
            rules=resolved_rules,
            sheet_name=req.sheet_name,
            demo_mode=req.demo_mode,
            upload_dir=cfg.upload_dir,
            on_event=on_event,
        )
        completed = RunDetailResponse(
            run_id=run_id,
            file_id=req.file_id,
            filename=filename,
            created_at=created_at,
            status="completed",
            mode=mode,  # type: ignore[arg-type]
            model_name=cfg.gemini_model if mode == "gemini" else "deterministic-engine",
            rules=resolved_rules,
            report=report,
            trace=trace,
            warnings=warnings,
            error=None,
            preview_rows=preview_rows,
            columns=columns,
        )
        save_run(completed, db_path=cfg.database_path)
        _push_sse_event(run_id, "run_completed", completed.model_dump())
    except AppError as exc:
        failed = RunDetailResponse(
            run_id=run_id,
            file_id=req.file_id,
            filename=filename,
            created_at=created_at,
            status="failed",
            mode="demo" if req.demo_mode else "gemini",
            model_name=cfg.gemini_model,
            rules=resolved_rules,
            report=None,
            trace=[],
            warnings=[],
            error=ErrorResponse(code=exc.code, message=exc.message, details=exc.details),
            preview_rows=preview_rows,
            columns=columns,
        )
        save_run(failed, db_path=cfg.database_path)
        _push_sse_event(run_id, "run_error", exc.to_dict())
    except Exception as exc:
        err = ErrorResponse(
            code="AGENT_EXECUTION_ERROR",
            message=f"Agent execution failed unexpectedly: {exc}",
            details={"type": type(exc).__name__},
        )
        failed = RunDetailResponse(
            run_id=run_id,
            file_id=req.file_id,
            filename=filename,
            created_at=created_at,
            status="failed",
            mode="demo" if req.demo_mode else "gemini",
            model_name=cfg.gemini_model,
            rules=resolved_rules,
            report=None,
            trace=[],
            warnings=[],
            error=err,
            preview_rows=preview_rows,
            columns=columns,
        )
        save_run(failed, db_path=cfg.database_path)
        _push_sse_event(run_id, "run_error", err.model_dump())


def _sse_format(event_name: str, data: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, default=str)}\n\n"


async def _stream_run_events(run_id: str) -> AsyncGenerator[str, None]:
    idx = 0
    while True:
        with _RUN_LOCK:
            history = _RUN_EVENT_HISTORY.get(run_id, [])
            q = _RUN_EVENT_QUEUES.get(run_id)
        while idx < len(history):
            item = history[idx]
            idx += 1
            yield _sse_format(item["event"], item["data"])
            if item["event"] in ("run_completed", "run_error"):
                return

        if q is None:
            # Check DB if already completed before stream connected
            existing = get_run(run_id, db_path=get_settings().database_path)
            if existing:
                if existing.status == "completed":
                    yield _sse_format("run_completed", existing.model_dump())
                    return
                if existing.status == "failed" and existing.error:
                    yield _sse_format("run_error", existing.error.model_dump())
                    return
            await asyncio.sleep(0.1)
            continue

        try:
            await asyncio.sleep(0.08)
        except asyncio.CancelledError:
            return


@app.post("/api/run")
async def start_agent_run(
    req: RunRequest,
    stream: bool = Query(default=False),
):
    cfg = get_settings()
    meta = get_stored_file(req.file_id, upload_dir=cfg.upload_dir)
    df, info = load_dataframe(req.file_id, sheet_name=req.sheet_name, upload_dir=cfg.upload_dir)

    if req.rules:
        resolved_rules = [parse_rule(r) for r in req.rules]
    else:
        resolved_rules = suggest_default_rules(df)

    run_id = uuid.uuid4().hex[:12]
    created_at = datetime.now(timezone.utc).isoformat()
    preview_rows = _df_to_records(df, max_rows=50)
    columns = list(df.columns)

    initial_mode = "demo" if (req.demo_mode or not cfg.has_valid_api_key) else "gemini"
    initial_record = RunDetailResponse(
        run_id=run_id,
        file_id=req.file_id,
        filename=meta.filename,
        created_at=created_at,
        status="running",
        mode=initial_mode,  # type: ignore[arg-type]
        model_name=cfg.gemini_model if initial_mode == "gemini" else "deterministic-engine",
        rules=resolved_rules,
        report=None,
        trace=[],
        warnings=info["parse_warnings"],
        error=None,
        preview_rows=preview_rows,
        columns=columns,
    )
    save_run(initial_record, db_path=cfg.database_path)

    with _RUN_LOCK:
        _RUN_EVENT_QUEUES[run_id] = queue.Queue()
        _RUN_EVENT_HISTORY[run_id] = [
            {"event": "run_started", "data": {"run_id": run_id, "filename": meta.filename, "mode": initial_mode}}
        ]

    thread = threading.Thread(
        target=_execute_run_worker,
        args=(run_id, req, resolved_rules, meta.filename, preview_rows, columns, created_at),
        daemon=True,
    )
    thread.start()

    if stream:
        return StreamingResponse(_stream_run_events(run_id), media_type="text/event-stream")

    return {"run_id": run_id, "status": "running", "mode": initial_mode}


@app.get("/api/runs/{run_id}/stream")
async def stream_agent_run(run_id: str) -> StreamingResponse:
    cfg = get_settings()
    run = get_run(run_id, db_path=cfg.database_path)
    if not run:
        raise ResourceNotFoundError(
            code="RUN_NOT_FOUND",
            message=f"Run '{run_id}' was not found.",
            details={"run_id": run_id},
        )
    return StreamingResponse(
        _stream_run_events(run_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/runs", response_model=list[RunSummaryItem])
def get_run_history(limit: int = Query(default=50, ge=1, le=200)) -> list[RunSummaryItem]:
    cfg = get_settings()
    return list_runs(limit=limit, db_path=cfg.database_path)


@app.delete("/api/runs")
def clear_run_history() -> dict[str, Any]:
    cfg = get_settings()
    deleted = clear_runs(db_path=cfg.database_path)
    return {"deleted": deleted, "status": "cleared"}


@app.delete("/api/runs/{run_id}")
def delete_single_run(run_id: str) -> dict[str, Any]:
    cfg = get_settings()
    removed = delete_run(run_id, db_path=cfg.database_path)
    if not removed:
        raise ResourceNotFoundError(
            code="RUN_NOT_FOUND",
            message=f"Run '{run_id}' was not found.",
            details={"run_id": run_id},
        )
    return {"deleted": run_id, "status": "deleted"}


@app.get("/api/runs/{run_id}", response_model=RunDetailResponse)
def get_run_detail(run_id: str) -> RunDetailResponse:
    cfg = get_settings()
    run = get_run(run_id, db_path=cfg.database_path)
    if not run:
        raise ResourceNotFoundError(
            code="RUN_NOT_FOUND",
            message=f"Run '{run_id}' was not found.",
            details={"run_id": run_id},
        )
    return run


@app.get("/api/runs/{run_id}/export")
def export_run(
    run_id: str,
    format: str = Query(default="json", pattern="^(pdf|csv|json)$"),
) -> Response:
    cfg = get_settings()
    run = get_run(run_id, db_path=cfg.database_path)
    if not run:
        raise ResourceNotFoundError(
            code="RUN_NOT_FOUND",
            message=f"Run '{run_id}' was not found.",
            details={"run_id": run_id},
        )

    stem = Path(run.filename).stem or run_id
    if format == "json":
        content = export_run_json(run)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{stem}_report_{run_id}.json"'},
        )
    if format == "csv":
        content = export_run_csv(run, upload_dir=cfg.upload_dir)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{stem}_flagged_{run_id}.csv"'},
        )
    if format == "pdf":
        content = export_run_pdf(run)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{stem}_report_{run_id}.pdf"'},
        )
    raise AppError(code="INVALID_FORMAT", message=f"Unsupported export format '{format}'.", status_code=400)
