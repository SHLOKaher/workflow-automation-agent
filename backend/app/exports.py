import csv
import io
import json
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from backend.schemas.models import RunDetailResponse
from backend.tools.spreadsheet import load_dataframe, _df_to_records


def _sanitize_latin1(text: Any) -> str:
    s = str(text if text is not None else "")
    return s.encode("latin-1", errors="replace").decode("latin-1")


def export_run_json(run: RunDetailResponse) -> bytes:
    payload = {
        "run_id": run.run_id,
        "file_id": run.file_id,
        "filename": run.filename,
        "created_at": run.created_at,
        "mode": run.mode,
        "model_name": run.model_name,
        "status_report": run.report.model_dump() if run.report else None,
        "warnings": run.warnings,
        "trace": [t.model_dump() for t in run.trace],
    }
    return json.dumps(payload, indent=2).encode("utf-8")


def export_run_csv(run: RunDetailResponse, upload_dir: str | None = None) -> bytes:
    output = io.StringIO()
    writer = csv.writer(output)
    exceptions = run.report.exceptions if run.report else []

    by_row: dict[int, list[dict[str, Any]]] = {}
    for exc in exceptions:
        by_row.setdefault(exc.row, []).append(exc.model_dump())

    severity_rank = {"high": 3, "medium": 2, "low": 1}

    try:
        df, _ = load_dataframe(run.file_id, upload_dir=upload_dir)
        records = _df_to_records(df)
        cols = list(df.columns)
    except Exception:
        # Fallback if original uploaded file was cleaned up
        cols = run.columns
        records = run.preview_rows

    if records and cols:
        headers = ["row_number", "is_flagged", "max_severity", "flag_rules", "flag_explanations"] + cols
        writer.writerow(headers)
        for idx, rec in enumerate(records, start=1):
            row_excs = by_row.get(idx, [])
            is_flagged = "YES" if row_excs else "NO"
            max_sev = ""
            if row_excs:
                max_sev = max(row_excs, key=lambda e: severity_rank.get(e["severity"], 0))["severity"].upper()
            rules_str = " | ".join(e["rule"] for e in row_excs)
            reasons_str = " | ".join(e["explanation"] for e in row_excs)
            writer.writerow(
                [idx, is_flagged, max_sev, rules_str, reasons_str] + [rec.get(c, "") for c in cols]
            )
    else:
        writer.writerow(["row", "column", "rule", "severity", "explanation"])
        for exc in exceptions:
            writer.writerow([exc.row, exc.column, exc.rule, exc.severity.upper(), exc.explanation])

    return output.getvalue().encode("utf-8-sig")


def export_run_pdf(run: RunDetailResponse) -> bytes:
    report = run.report
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Header banner
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 28, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(12, 7)
    pdf.cell(0, 8, _sanitize_latin1("Workflow Automation Agent - Status Report"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_x(12)
    pdf.cell(
        0,
        5,
        _sanitize_latin1(f"File: {run.filename}  |  Run ID: {run.run_id}  |  Mode: {run.mode.upper()}  |  {run.created_at[:19]} UTC"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.set_y(34)
    pdf.set_text_color(15, 23, 42)

    if not report:
        pdf.set_font("Helvetica", "", 11)
        pdf.cell(0, 8, "No report data available for this run.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        return bytes(pdf.output())

    # Overall status badge & stats
    status_colors = {
        "green": (22, 163, 74),
        "amber": (217, 119, 6),
        "red": (220, 38, 38),
    }
    r, g, b = status_colors.get(report.overall_status, (100, 116, 139))
    pdf.set_fill_color(r, g, b)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(42, 9, _sanitize_latin1(f"STATUS: {report.overall_status.upper()}"), fill=True, align="C")

    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_x(60)
    pdf.cell(48, 9, _sanitize_latin1(f"Total Rows: {report.total_rows}"), border=1, align="C")
    pdf.set_x(112)
    pdf.cell(48, 9, _sanitize_latin1(f"Exceptions: {report.exceptions_count}"), border=1, align="C")
    pdf.set_x(164)
    high_cnt = sum(1 for e in report.exceptions if e.severity == "high")
    pdf.cell(34, 9, _sanitize_latin1(f"High: {high_cnt}"), border=1, align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    # Status Note Box
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, "Executive Status Note", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, _sanitize_latin1(report.status_note), border=1, fill=True)

    # Recommended Actions
    if report.recommended_actions:
        pdf.ln(5)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 7, "Recommended Actions", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 10)
        for idx, action in enumerate(report.recommended_actions, start=1):
            pdf.multi_cell(0, 5.5, _sanitize_latin1(f"{idx}. {action}"))

    # Flagged Exceptions Table (highlighted)
    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, _sanitize_latin1(f"Flagged Exceptions ({len(report.exceptions)})"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    if not report.exceptions:
        pdf.set_font("Helvetica", "I", 10)
        pdf.cell(0, 7, "No exceptions were flagged in this dataset.", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    else:
        col_widths = [14, 28, 42, 20, 82]
        headers = ["Row", "Column", "Rule", "Severity", "Explanation"]
        pdf.set_fill_color(30, 41, 59)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 9)
        for w, h in zip(col_widths, headers):
            pdf.cell(w, 7, h, border=1, fill=True, align="C")
        pdf.ln()

        pdf.set_font("Helvetica", "", 8.5)
        for exc in report.exceptions:
            if exc.severity == "high":
                pdf.set_fill_color(254, 226, 226)
                pdf.set_text_color(153, 27, 27)
            elif exc.severity == "medium":
                pdf.set_fill_color(254, 243, 199)
                pdf.set_text_color(146, 64, 14)
            else:
                pdf.set_fill_color(241, 245, 249)
                pdf.set_text_color(51, 65, 85)

            exp_text = _sanitize_latin1(exc.explanation)
            if len(exp_text) > 72:
                exp_text = exp_text[:69] + "..."
            rule_text = _sanitize_latin1(exc.rule)
            if len(rule_text) > 26:
                rule_text = rule_text[:23] + "..."
            col_text = _sanitize_latin1(exc.column)
            if len(col_text) > 16:
                col_text = col_text[:13] + "..."

            row_vals = [str(exc.row), col_text, rule_text, exc.severity.upper(), exp_text]
            for idx_c, (w, val) in enumerate(zip(col_widths, row_vals)):
                align = "C" if idx_c in (0, 3) else "L"
                pdf.cell(w, 6.5, val, border=1, fill=True, align=align)
            pdf.ln()

    return bytes(pdf.output())
