from pathlib import Path
import pandas as pd

from backend.app.errors import RuleValidationError
from backend.app.storage import save_uploaded_bytes
from backend.schemas.models import RuleDefinition
from backend.tools.spreadsheet import detect_exceptions_tool, parse_rule, read_spreadsheet_tool


def _save_csv(tmp_path: Path, name: str, content: str) -> str:
    meta = save_uploaded_bytes(
        filename=name,
        content=content.encode("utf-8"),
        upload_dir=str(tmp_path),
    )
    return meta.file_id


def test_detect_exceptions_numeric_date_blank_duplicate(tmp_path: Path):
    csv_data = (
        "invoice_id,vendor,amount,due_date,status\n"
        "INV-1,Acme,15000,2026-12-30,Approved\n"
        "INV-2,Beta,2500,2020-01-10,Pending\n"
        "INV-3,,500,2026-12-31,\n"
        "INV-2,Beta,2500,2026-12-31,Approved\n"
    )
    file_id = _save_csv(tmp_path, "test_invoices.csv", csv_data)

    rules = [
        RuleDefinition(column="amount", operator="gt", value=10000, severity="high"),
        RuleDefinition(column="due_date", operator="in_past", severity="high"),
        RuleDefinition(column="status", operator="is_blank", severity="medium"),
        RuleDefinition(column="invoice_id", operator="duplicate", severity="high"),
        RuleDefinition(column="vendor", operator="missing_required", severity="medium"),
    ]
    res = detect_exceptions_tool(file_id=file_id, rules=rules, upload_dir=str(tmp_path))

    assert res["total_rows"] == 4
    assert res["exceptions_count"] == 6  # INV-1 amount, INV-2 past, INV-2 dup x2, INV-3 blank status & missing vendor
    assert res["summary_by_severity"]["high"] == 4
    assert res["summary_by_severity"]["medium"] == 2
    rows_flagged = {e["row"] for e in res["exceptions"]}
    assert rows_flagged == {1, 2, 3, 4}


def test_detect_exceptions_default_rules_when_empty(tmp_path: Path):
    csv_data = (
        "invoice_id,vendor,amount,due_date,status\n"
        "INV-10,Alpha,12000,2026-12-25,Approved\n"
        "INV-11,Gamma,400,2026-12-26,\n"
    )
    file_id = _save_csv(tmp_path, "defaults.csv", csv_data)
    res = detect_exceptions_tool(file_id=file_id, rules=[], upload_dir=str(tmp_path))

    assert res["exceptions_count"] == 2
    assert any(e["column"] == "amount" and e["row"] == 1 for e in res["exceptions"])
    assert any(e["column"] == "status" and e["row"] == 2 for e in res["exceptions"])


def test_detect_exceptions_string_rule_parsing(tmp_path: Path):
    csv_data = (
        "task_id,owner,hours,due_date,status\n"
        "T-1,Alice,120,2022-05-01,\n"
        "T-2,Bob,10,2028-01-01,Done\n"
    )
    file_id = _save_csv(tmp_path, "tasks.csv", csv_data)
    res = detect_exceptions_tool(
        file_id=file_id,
        rules=["hours > 80", "due_date in the past", "status is blank"],
        upload_dir=str(tmp_path),
    )
    assert res["exceptions_count"] == 3
    assert all(e["row"] == 1 for e in res["exceptions"])


def test_detect_exceptions_missing_column_suggests_closest(tmp_path: Path):
    csv_data = "invoice_id,amount,status\nINV-1,100,Open\n"
    file_id = _save_csv(tmp_path, "cols.csv", csv_data)

    try:
        detect_exceptions_tool(
            file_id=file_id,
            rules=[RuleDefinition(column="amnt", operator="gt", value=50)],
            upload_dir=str(tmp_path),
        )
        assert False, "Expected RuleValidationError for missing column"
    except RuleValidationError as exc:
        assert exc.code == "MISSING_COLUMN"
        assert "amount" in exc.details["suggestions"]


def test_partial_parse_unparseable_number_and_date(tmp_path: Path):
    csv_data = (
        "id,amount,due_date\n"
        "1,not_a_number,2026-12-30\n"
        "2,5000,bad_date\n"
        "3,20000,2026-12-30\n"
    )
    file_id = _save_csv(tmp_path, "partial.csv", csv_data)
    res = detect_exceptions_tool(
        file_id=file_id,
        rules=[
            parse_rule("amount > 10000"),
            parse_rule("due_date in the past"),
        ],
        upload_dir=str(tmp_path),
    )
    assert res["total_rows"] == 3
    assert len(res["parse_warnings"]) == 2
    assert res["exceptions_count"] == 3  # row 1 bad num, row 2 bad date, row 3 amount > 10000


def test_read_spreadsheet_xlsx(tmp_path: Path):
    xlsx_path = tmp_path / "sample.xlsx"
    df = pd.DataFrame([{"task_id": "T1", "status": "Open"}, {"task_id": "T2", "status": "Done"}])
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Tasks", index=False)

    meta = save_uploaded_bytes("sample.xlsx", xlsx_path.read_bytes(), upload_dir=str(tmp_path))
    info = read_spreadsheet_tool(meta.file_id, upload_dir=str(tmp_path))
    assert info["row_count"] == 2
    assert info["active_sheet"] == "Tasks"
    assert info["columns"] == ["task_id", "status"]
