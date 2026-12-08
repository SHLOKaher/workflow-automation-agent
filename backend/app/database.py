import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

from backend.app.config import get_settings
from backend.schemas.models import (
    ErrorResponse,
    RuleDefinition,
    RunDetailResponse,
    RunSummaryItem,
    StatusReport,
    ToolTraceItem,
)


def _get_conn(db_path: Optional[str] = None) -> sqlite3.Connection:
    settings = get_settings()
    target = Path(db_path or settings.database_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            file_id TEXT NOT NULL,
            filename TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL,
            mode TEXT NOT NULL,
            model_name TEXT NOT NULL,
            rules_json TEXT NOT NULL,
            report_json TEXT,
            trace_json TEXT NOT NULL,
            warnings_json TEXT NOT NULL,
            error_json TEXT,
            preview_rows_json TEXT NOT NULL,
            columns_json TEXT NOT NULL
        )
        """
    )
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    conn = _get_conn(db_path)
    try:
        conn.commit()
    finally:
        conn.close()


def save_run(run: RunDetailResponse, db_path: Optional[str] = None) -> None:
    conn = _get_conn(db_path)
    try:
        conn.execute(
            """
            INSERT INTO runs (
                run_id, file_id, filename, created_at, status, mode, model_name,
                rules_json, report_json, trace_json, warnings_json, error_json,
                preview_rows_json, columns_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET
                status=excluded.status,
                mode=excluded.mode,
                model_name=excluded.model_name,
                rules_json=excluded.rules_json,
                report_json=excluded.report_json,
                trace_json=excluded.trace_json,
                warnings_json=excluded.warnings_json,
                error_json=excluded.error_json,
                preview_rows_json=excluded.preview_rows_json,
                columns_json=excluded.columns_json
            """,
            (
                run.run_id,
                run.file_id,
                run.filename,
                run.created_at,
                run.status,
                run.mode,
                run.model_name,
                json.dumps([r.model_dump() for r in run.rules]),
                json.dumps(run.report.model_dump()) if run.report else None,
                json.dumps([t.model_dump() for t in run.trace]),
                json.dumps(run.warnings),
                json.dumps(run.error.model_dump()) if run.error else None,
                json.dumps(run.preview_rows, default=str),
                json.dumps(run.columns),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _row_to_detail(row: sqlite3.Row) -> RunDetailResponse:
    report_raw = json.loads(row["report_json"]) if row["report_json"] else None
    error_raw = json.loads(row["error_json"]) if row["error_json"] else None
    return RunDetailResponse(
        run_id=row["run_id"],
        file_id=row["file_id"],
        filename=row["filename"],
        created_at=row["created_at"],
        status=row["status"],
        mode=row["mode"],
        model_name=row["model_name"],
        rules=[RuleDefinition(**r) for r in json.loads(row["rules_json"])],
        report=StatusReport(**report_raw) if report_raw else None,
        trace=[ToolTraceItem(**t) for t in json.loads(row["trace_json"])],
        warnings=json.loads(row["warnings_json"]),
        error=ErrorResponse(**error_raw) if error_raw else None,
        preview_rows=json.loads(row["preview_rows_json"]),
        columns=json.loads(row["columns_json"]),
    )


def get_run(run_id: str, db_path: Optional[str] = None) -> Optional[RunDetailResponse]:
    conn = _get_conn(db_path)
    try:
        cur = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,))
        row = cur.fetchone()
        return _row_to_detail(row) if row else None
    finally:
        conn.close()


def list_runs(limit: int = 50, db_path: Optional[str] = None) -> list[RunSummaryItem]:
    conn = _get_conn(db_path)
    try:
        cur = conn.execute(
            "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        rows = cur.fetchall()
        summaries: list[RunSummaryItem] = []
        for row in rows:
            report_raw: Optional[dict[str, Any]] = (
                json.loads(row["report_json"]) if row["report_json"] else None
            )
            summaries.append(
                RunSummaryItem(
                    run_id=row["run_id"],
                    file_id=row["file_id"],
                    filename=row["filename"],
                    created_at=row["created_at"],
                    status=row["status"],
                    mode=row["mode"],
                    model_name=row["model_name"],
                    overall_status=report_raw.get("overall_status") if report_raw else None,
                    total_rows=report_raw.get("total_rows", 0) if report_raw else 0,
                    exceptions_count=report_raw.get("exceptions_count", 0) if report_raw else 0,
                )
            )
        return summaries
    finally:
        conn.close()


def delete_run(run_id: str, db_path: Optional[str] = None) -> bool:
    conn = _get_conn(db_path)
    try:
        cur = conn.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def clear_runs(db_path: Optional[str] = None) -> int:
    conn = _get_conn(db_path)
    try:
        cur = conn.execute("DELETE FROM runs")
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()
