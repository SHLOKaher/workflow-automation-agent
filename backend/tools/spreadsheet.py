import difflib
import math
import re
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional, Union

import openpyxl
import pandas as pd

from backend.app.errors import FileValidationError, RuleValidationError
from backend.app.storage import get_stored_file
from backend.schemas.models import ExceptionItem, OverallStatus, RuleDefinition, Severity


def _json_safe_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    if pd.isna(val):
        return None
    if isinstance(val, (pd.Timestamp, datetime)):
        return val.strftime("%Y-%m-%d") if val.hour == 0 and val.minute == 0 and val.second == 0 else val.isoformat()
    if isinstance(val, date):
        return val.isoformat()
    if hasattr(val, "item"):
        return val.item()
    return val


def _df_to_records(df: pd.DataFrame, max_rows: Optional[int] = None) -> list[dict[str, Any]]:
    subset = df.head(max_rows) if max_rows is not None else df
    records: list[dict[str, Any]] = []
    for _, row in subset.iterrows():
        records.append({str(col): _json_safe_value(row[col]) for col in df.columns})
    return records


def _is_blank(val: Any) -> bool:
    if val is None:
        return True
    try:
        if pd.isna(val):
            return True
    except (TypeError, ValueError):
        pass
    s = str(val).strip()
    return s == "" or s.lower() in {"nan", "nat", "none", "null"}


def _parse_number(val: Any) -> Optional[float]:
    if _is_blank(val):
        return None
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        if math.isnan(float(val)) or math.isinf(float(val)):
            return None
        return float(val)
    cleaned = str(val).strip().replace(",", "")
    for prefix in ("$", "€", "£", "₹"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    try:
        num = float(cleaned)
        if math.isnan(num) or math.isinf(num):
            return None
        return num
    except ValueError:
        return None


def _parse_date(val: Any) -> Optional[date]:
    if _is_blank(val):
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    try:
        ts = pd.to_datetime(val, errors="raise")
        if pd.isna(ts):
            return None
        return ts.date()
    except Exception:
        return None


def load_dataframe(
    file_id: str,
    sheet_name: Optional[str] = None,
    upload_dir: Optional[str] = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    meta = get_stored_file(file_id, upload_dir=upload_dir)
    path: Path = meta.path
    parse_warnings: list[str] = []
    sheet_names: list[str] = []
    active_sheet: Optional[str] = None

    if meta.file_type == "csv":
        bad_lines: list[str] = []

        def _bad_line_handler(bad_line: list[str]) -> None:
            bad_lines.append(", ".join(bad_line[:6]))
            return None

        last_err: Optional[Exception] = None
        df: Optional[pd.DataFrame] = None
        for encoding in ("utf-8-sig", "utf-8", "latin-1"):
            bad_lines.clear()
            try:
                df = pd.read_csv(
                    path,
                    encoding=encoding,
                    engine="python",
                    on_bad_lines=_bad_line_handler,
                )
                break
            except pd.errors.EmptyDataError as exc:
                raise FileValidationError(
                    code="EMPTY_FILE",
                    message=f"CSV file '{meta.filename}' contains no columns or rows.",
                    details={"filename": meta.filename},
                ) from exc
            except UnicodeDecodeError as exc:
                last_err = exc
                continue
            except Exception as exc:
                last_err = exc
                break

        if df is None:
            raise FileValidationError(
                code="CORRUPT_FILE",
                message=f"Unable to parse CSV file '{meta.filename}': {last_err}",
                details={"filename": meta.filename},
            )

        if bad_lines:
            parse_warnings.append(
                f"Skipped {len(bad_lines)} malformed CSV line(s) during partial parse (e.g. '{bad_lines[0]}')."
            )
    elif meta.file_type == "xlsx":
        try:
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            sheet_names = list(wb.sheetnames)
            wb.close()
        except (zipfile.BadZipFile, Exception) as exc:
            raise FileValidationError(
                code="CORRUPT_FILE",
                message=f"Unable to open Excel workbook '{meta.filename}'. The file may be corrupted.",
                details={"filename": meta.filename, "error": str(exc)},
            ) from exc

        if not sheet_names:
            raise FileValidationError(
                code="EMPTY_FILE",
                message=f"Excel workbook '{meta.filename}' has no worksheets.",
                details={"filename": meta.filename},
            )

        active_sheet = sheet_name or sheet_names[0]
        if active_sheet not in sheet_names:
            suggestions = difflib.get_close_matches(active_sheet, sheet_names, n=3, cutoff=0.3)
            raise FileValidationError(
                code="SHEET_NOT_FOUND",
                message=f"Sheet '{active_sheet}' not found in '{meta.filename}'. Available sheets: {', '.join(sheet_names)}.",
                details={"sheet_name": active_sheet, "suggestions": suggestions, "available_sheets": sheet_names},
            )

        try:
            df = pd.read_excel(path, sheet_name=active_sheet, engine="openpyxl")
        except Exception as exc:
            raise FileValidationError(
                code="CORRUPT_FILE",
                message=f"Failed reading sheet '{active_sheet}' in '{meta.filename}': {exc}",
                details={"filename": meta.filename, "sheet_name": active_sheet},
            ) from exc
    else:
        raise FileValidationError(
            code="UNSUPPORTED_FILE_TYPE",
            message=f"Unsupported file type '{meta.file_type}'.",
        )

    # Normalize column names to strings and strip whitespace
    df.columns = [str(c).strip() for c in df.columns]
    # Drop completely empty columns named Unnamed:* if all NaN
    unnamed_empty = [
        c for c in df.columns if c.startswith("Unnamed:") and df[c].isna().all()
    ]
    if unnamed_empty:
        df = df.drop(columns=unnamed_empty)

    if len(df.columns) == 0 or len(df) == 0:
        raise FileValidationError(
            code="EMPTY_FILE",
            message=f"Spreadsheet '{meta.filename}' has no data rows or columns.",
            details={"filename": meta.filename},
        )

    return df, {
        "file_id": meta.file_id,
        "filename": meta.filename,
        "file_type": meta.file_type,
        "size_bytes": meta.size_bytes,
        "sheet_names": sheet_names,
        "active_sheet": active_sheet,
        "parse_warnings": parse_warnings,
    }


def suggest_default_rules(df: pd.DataFrame) -> list[RuleDefinition]:
    cols = list(df.columns)
    lower_map = {c.lower(): c for c in cols}
    rules: list[RuleDefinition] = []

    # Numeric threshold rule
    for candidate in ("amount", "total", "invoice_amount", "cost", "budget", "price", "balance"):
        if candidate in lower_map:
            col = lower_map[candidate]
            rules.append(
                RuleDefinition(
                    id=f"default-{col}-gt",
                    column=col,
                    operator="gt",
                    value=10000,
                    severity="high",
                    description=f"{col} exceeds 10,000",
                )
            )
            break

    # Past due date rule
    for candidate in ("due_date", "deadline", "payment_due", "target_date", "end_date"):
        if candidate in lower_map:
            col = lower_map[candidate]
            rules.append(
                RuleDefinition(
                    id=f"default-{col}-past",
                    column=col,
                    operator="in_past",
                    severity="high",
                    description=f"{col} is in the past",
                )
            )
            break

    # Blank status rule
    for candidate in ("status", "state", "approval_status", "stage"):
        if candidate in lower_map:
            col = lower_map[candidate]
            rules.append(
                RuleDefinition(
                    id=f"default-{col}-blank",
                    column=col,
                    operator="is_blank",
                    severity="medium",
                    description=f"{col} is blank",
                )
            )
            break

    # Duplicate ID rule
    for candidate in ("invoice_id", "task_id", "id", "order_id", "record_id", "ticket_id"):
        if candidate in lower_map:
            col = lower_map[candidate]
            rules.append(
                RuleDefinition(
                    id=f"default-{col}-dup",
                    column=col,
                    operator="duplicate",
                    severity="high",
                    description=f"Duplicate values in {col}",
                )
            )
            break

    # Missing required field on owner/vendor/assignee
    for candidate in ("vendor", "owner", "assignee", "client", "customer", "email"):
        if candidate in lower_map:
            col = lower_map[candidate]
            rules.append(
                RuleDefinition(
                    id=f"default-{col}-req",
                    column=col,
                    operator="missing_required",
                    severity="medium",
                    description=f"Missing required {col}",
                )
            )
            break

    if not rules:
        first_col = cols[0]
        rules.append(
            RuleDefinition(
                id="default-dup",
                column=first_col,
                operator="duplicate",
                severity="medium",
                description=f"Duplicate values in {first_col}",
            )
        )
        rules.append(
            RuleDefinition(
                id="default-missing",
                column="*",
                operator="missing_required",
                severity="medium",
                description="Missing required fields across row",
            )
        )

    return rules


def parse_rule(raw: Union[RuleDefinition, dict[str, Any], str]) -> RuleDefinition:
    if isinstance(raw, RuleDefinition):
        return raw
    if isinstance(raw, dict):
        return RuleDefinition(**raw)

    text = str(raw).strip()
    if not text:
        raise RuleValidationError(code="INVALID_RULE", message="Rule string cannot be empty.")

    lower = text.lower()

    # Pattern: duplicates
    dup_match = re.match(r"^(?:duplicate|duplicates)\s*(?:in|on|of)?\s*[:\-]?\s*([a-zA-Z0-9_ \-]+)?$", lower)
    if dup_match:
        col = (dup_match.group(1) or "*").strip()
        # Recover original casing if possible
        if col != "*":
            orig_slice = text[len(text) - len(col):].strip()
            col = orig_slice or col
        return RuleDefinition(column=col, operator="duplicate", severity="high", description=text)

    # Pattern: missing required fields
    if "missing required" in lower or lower == "missing_required":
        col_match = re.search(r"missing required\s+(?:field|column|value)?\s*(?:in|on|for)?\s*([a-zA-Z0-9_]+)?", lower)
        col = "*"
        if col_match and col_match.group(1) and col_match.group(1) not in {"fields", "columns", "values"}:
            col = col_match.group(1)
        return RuleDefinition(column=col, operator="missing_required", severity="medium", description=text)

    # Pattern: "<col> in the past" / "<col> in_past"
    past_match = re.match(r"^([a-zA-Z0-9_ \-]+?)\s+(?:is\s+)?in(?:_|\s+the\s+)past$", text, re.IGNORECASE)
    if past_match:
        return RuleDefinition(column=past_match.group(1).strip(), operator="in_past", severity="high", description=text)

    future_match = re.match(r"^([a-zA-Z0-9_ \-]+?)\s+(?:is\s+)?in(?:_|\s+the\s+)future$", text, re.IGNORECASE)
    if future_match:
        return RuleDefinition(column=future_match.group(1).strip(), operator="in_future", severity="medium", description=text)

    # Pattern: "<col> is blank" / "<col> is empty"
    blank_match = re.match(r"^([a-zA-Z0-9_ \-]+?)\s+(?:is\s+)?(?:blank|empty|missing|null)$", text, re.IGNORECASE)
    if blank_match:
        return RuleDefinition(column=blank_match.group(1).strip(), operator="is_blank", severity="medium", description=text)

    not_blank_match = re.match(r"^([a-zA-Z0-9_ \-]+?)\s+(?:is\s+)?not\s+(?:blank|empty)$", text, re.IGNORECASE)
    if not_blank_match:
        return RuleDefinition(column=not_blank_match.group(1).strip(), operator="not_blank", severity="low", description=text)

    # Pattern: "<col> > 10000" etc.
    cmp_match = re.match(r"^([a-zA-Z0-9_ \-]+?)\s*(>=|<=|!=|==|>|<|=)\s*(.+)$", text)
    if cmp_match:
        col = cmp_match.group(1).strip()
        sym = cmp_match.group(2)
        val_raw = cmp_match.group(3).strip().strip("'\"")
        op_map = {">": "gt", ">=": "gte", "<": "lt", "<=": "lte", "=": "eq", "==": "eq", "!=": "neq"}
        val: Union[float, str] = val_raw
        num = _parse_number(val_raw)
        if num is not None:
            val = num
        return RuleDefinition(column=col, operator=op_map[sym], value=val, severity="medium", description=text)

    # Pattern: "<col> contains <val>"
    contains_match = re.match(r"^([a-zA-Z0-9_ \-]+?)\s+contains\s+(.+)$", text, re.IGNORECASE)
    if contains_match:
        return RuleDefinition(
            column=contains_match.group(1).strip(),
            operator="contains",
            value=contains_match.group(2).strip().strip("'\""),
            severity="medium",
            description=text,
        )

    raise RuleValidationError(
        code="INVALID_RULE",
        message=f"Could not parse rule '{text}'. Use structured rules or formats like 'amount > 10000', 'due_date in the past', 'status is blank', or 'duplicate invoice_id'.",
        details={"rule": text},
    )


def _resolve_column(requested_col: str, available_columns: list[str]) -> str:
    if requested_col == "*":
        return "*"
    if requested_col in available_columns:
        return requested_col
    lower_map = {c.lower(): c for c in available_columns}
    if requested_col.lower() in lower_map:
        return lower_map[requested_col.lower()]

    # Fuzzy suggestions (case-insensitive)
    lower_cols = list(lower_map.keys())
    close_lower = difflib.get_close_matches(requested_col.lower(), lower_cols, n=3, cutoff=0.4)
    suggestions = [lower_map[c] for c in close_lower]
    if not suggestions:
        suggestions = available_columns[:3]

    raise RuleValidationError(
        code="MISSING_COLUMN",
        message=f"Column '{requested_col}' was not found in the spreadsheet. Closest matches: {', '.join(suggestions)}.",
        details={
            "column": requested_col,
            "suggestions": suggestions,
            "available_columns": available_columns,
        },
    )


def _rule_label(rule: RuleDefinition) -> str:
    if rule.description:
        return rule.description
    if rule.value is not None:
        return f"{rule.column} {rule.operator} {rule.value}"
    return f"{rule.column} {rule.operator}"


def read_spreadsheet_tool(
    file_id: str,
    sheet_name: Optional[str] = None,
    upload_dir: Optional[str] = None,
) -> dict[str, Any]:
    df, meta = load_dataframe(file_id, sheet_name=sheet_name, upload_dir=upload_dir)
    dtypes = {str(col): str(dtype) for col, dtype in df.dtypes.items()}
    sample_rows = _df_to_records(df, max_rows=10)
    return {
        "file_id": meta["file_id"],
        "filename": meta["filename"],
        "sheet_names": meta["sheet_names"],
        "active_sheet": meta["active_sheet"],
        "columns": list(df.columns),
        "row_count": int(len(df)),
        "dtypes": dtypes,
        "sample_rows": sample_rows,
        "parse_warnings": meta["parse_warnings"],
    }


def detect_exceptions_tool(
    file_id: str,
    rules: list[Union[RuleDefinition, dict[str, Any], str]],
    sheet_name: Optional[str] = None,
    upload_dir: Optional[str] = None,
) -> dict[str, Any]:
    df, meta = load_dataframe(file_id, sheet_name=sheet_name, upload_dir=upload_dir)
    parse_warnings: list[str] = list(meta["parse_warnings"])

    if not rules:
        parsed_rules = suggest_default_rules(df)
    else:
        parsed_rules = [parse_rule(r) for r in rules]

    available_cols = list(df.columns)
    resolved_rules: list[RuleDefinition] = []
    for r in parsed_rules:
        resolved_col = _resolve_column(r.column, available_cols)
        resolved_rules.append(r.model_copy(update={"column": resolved_col}))

    exceptions: list[ExceptionItem] = []
    today = date.today()

    for rule in resolved_rules:
        label = _rule_label(rule)
        col = rule.column
        op = rule.operator
        sev: Severity = rule.severity

        if op == "duplicate":
            target_col = available_cols[0] if col == "*" else col
            seen: dict[str, list[int]] = {}
            for idx, val in enumerate(df[target_col], start=1):
                if _is_blank(val):
                    continue
                key = str(val).strip()
                seen.setdefault(key, []).append(idx)
            for key, rows in seen.items():
                if len(rows) > 1:
                    for row_num in rows:
                        exceptions.append(
                            ExceptionItem(
                                row=row_num,
                                column=target_col,
                                rule=label,
                                severity=sev,
                                explanation=f"Duplicate value '{key}' in '{target_col}' (appears in rows {', '.join(map(str, rows))}).",
                            )
                        )
            continue

        if op == "missing_required":
            target_cols = available_cols if col == "*" else [col]
            for idx, (_, row_series) in enumerate(df.iterrows(), start=1):
                for c in target_cols:
                    if _is_blank(row_series[c]):
                        exceptions.append(
                            ExceptionItem(
                                row=idx,
                                column=c,
                                rule=label,
                                severity=sev,
                                explanation=f"Required field '{c}' is missing or blank.",
                            )
                        )
            continue

        if col == "*":
            # Fallback if '*' used with other operators
            continue

        if op in {"gt", "gte", "lt", "lte"}:
            threshold = _parse_number(rule.value)
            if threshold is None:
                raise RuleValidationError(
                    code="INVALID_RULE_VALUE",
                    message=f"Rule '{label}' requires a numeric comparison value, got '{rule.value}'.",
                    details={"rule": label, "value": rule.value},
                )
            unparseable_rows: list[int] = []
            for idx, val in enumerate(df[col], start=1):
                if _is_blank(val):
                    continue
                num = _parse_number(val)
                if num is None:
                    unparseable_rows.append(idx)
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity="medium",
                            explanation=f"Value '{val}' in '{col}' could not be parsed as a number while checking '{label}'.",
                        )
                    )
                    continue
                matched = (
                    (op == "gt" and num > threshold)
                    or (op == "gte" and num >= threshold)
                    or (op == "lt" and num < threshold)
                    or (op == "lte" and num <= threshold)
                )
                if matched:
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity=sev,
                            explanation=f"Value {num:g} in '{col}' violates rule '{label}'.",
                        )
                    )
            if unparseable_rows:
                parse_warnings.append(
                    f"Partial parse warning: column '{col}' had {len(unparseable_rows)} non-numeric value(s) at row(s) {', '.join(map(str, unparseable_rows[:5]))}."
                )
            continue

        if op in {"in_past", "in_future"}:
            unparseable_dates: list[int] = []
            for idx, val in enumerate(df[col], start=1):
                if _is_blank(val):
                    continue
                parsed = _parse_date(val)
                if parsed is None:
                    unparseable_dates.append(idx)
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity="medium",
                            explanation=f"Date '{val}' in '{col}' could not be parsed while checking '{label}'.",
                        )
                    )
                    continue
                if op == "in_past" and parsed < today:
                    days_ago = (today - parsed).days
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity=sev,
                            explanation=f"Date {parsed.isoformat()} in '{col}' is {days_ago} day(s) in the past.",
                        )
                    )
                elif op == "in_future" and parsed > today:
                    days_ahead = (parsed - today).days
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity=sev,
                            explanation=f"Date {parsed.isoformat()} in '{col}' is {days_ahead} day(s) in the future.",
                        )
                    )
            if unparseable_dates:
                parse_warnings.append(
                    f"Partial parse warning: column '{col}' had {len(unparseable_dates)} invalid date(s) at row(s) {', '.join(map(str, unparseable_dates[:5]))}."
                )
            continue

        if op == "is_blank":
            for idx, val in enumerate(df[col], start=1):
                if _is_blank(val):
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity=sev,
                            explanation=f"Column '{col}' is blank on row {idx}.",
                        )
                    )
            continue

        if op == "not_blank":
            for idx, val in enumerate(df[col], start=1):
                if not _is_blank(val):
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity=sev,
                            explanation=f"Column '{col}' is unexpectedly populated ('{val}') on row {idx}.",
                        )
                    )
            continue

        if op in {"eq", "neq", "contains", "regex"}:
            target = "" if rule.value is None else str(rule.value)
            compiled_regex: Optional[re.Pattern[str]] = None
            if op == "regex":
                try:
                    compiled_regex = re.compile(target, re.IGNORECASE)
                except re.error as exc:
                    raise RuleValidationError(
                        code="INVALID_REGEX",
                        message=f"Invalid regular expression '{target}' in rule '{label}': {exc}",
                        details={"pattern": target},
                    ) from exc

            for idx, val in enumerate(df[col], start=1):
                if _is_blank(val):
                    continue
                val_str = str(val).strip()
                matched = False
                if op == "eq":
                    num_val = _parse_number(val)
                    num_target = _parse_number(target)
                    if num_val is not None and num_target is not None:
                        matched = num_val == num_target
                    else:
                        matched = val_str.lower() == target.lower()
                elif op == "neq":
                    num_val = _parse_number(val)
                    num_target = _parse_number(target)
                    if num_val is not None and num_target is not None:
                        matched = num_val != num_target
                    else:
                        matched = val_str.lower() != target.lower()
                elif op == "contains":
                    matched = target.lower() in val_str.lower()
                elif op == "regex" and compiled_regex is not None:
                    matched = bool(compiled_regex.search(val_str))

                if matched:
                    exceptions.append(
                        ExceptionItem(
                            row=idx,
                            column=col,
                            rule=label,
                            severity=sev,
                            explanation=f"Value '{val_str}' in '{col}' triggered rule '{label}'.",
                        )
                    )

    exceptions.sort(key=lambda e: (e.row, e.column))
    severity_counts = {"high": 0, "medium": 0, "low": 0}
    for exc in exceptions:
        severity_counts[exc.severity] = severity_counts.get(exc.severity, 0) + 1

    return {
        "file_id": file_id,
        "filename": meta["filename"],
        "total_rows": int(len(df)),
        "rules_evaluated": [_rule_label(r) for r in resolved_rules],
        "exceptions_count": len(exceptions),
        "summary_by_severity": severity_counts,
        "exceptions": [e.model_dump() for e in exceptions],
        "parse_warnings": parse_warnings,
    }


def compute_overall_status(total_rows: int, exceptions: list[dict[str, Any]]) -> OverallStatus:
    if not exceptions:
        return "green"
    high_count = sum(1 for e in exceptions if e.get("severity") == "high")
    flagged_rows = len({e.get("row") for e in exceptions})
    rate = flagged_rows / max(total_rows, 1)
    if high_count >= 3 or rate >= 0.3:
        return "red"
    return "amber"


def write_status_note_tool(summary_inputs: dict[str, Any]) -> dict[str, Any]:
    filename = str(summary_inputs.get("filename") or "the spreadsheet")
    total_rows = int(summary_inputs.get("total_rows") or 0)
    exceptions = summary_inputs.get("exceptions") or []
    exceptions_count = int(summary_inputs.get("exceptions_count", len(exceptions)))
    parse_warnings = summary_inputs.get("parse_warnings") or []
    custom_note = summary_inputs.get("draft_note")

    high_count = sum(1 for e in exceptions if e.get("severity") == "high")
    medium_count = sum(1 for e in exceptions if e.get("severity") == "medium")
    low_count = sum(1 for e in exceptions if e.get("severity") == "low")
    flagged_rows = len({e.get("row") for e in exceptions})
    overall_status: OverallStatus = summary_inputs.get("overall_status") or compute_overall_status(
        total_rows, exceptions
    )

    if custom_note and isinstance(custom_note, str) and len(custom_note.strip()) >= 20:
        status_note = custom_note.strip()
    else:
        if exceptions_count == 0:
            status_note = (
                f"Automated review of {filename} completed across all {total_rows} rows with zero rule violations detected. "
                "Every evaluated column passed threshold, completeness, date, and uniqueness checks cleanly. "
                "No immediate remediation is required, and the dataset is cleared for downstream processing."
            )
        else:
            top_cols = []
            for e in exceptions:
                col = e.get("column")
                if col and col not in top_cols:
                    top_cols.append(col)
                if len(top_cols) >= 3:
                    break
            col_summary = ", ".join(top_cols) if top_cols else "multiple columns"
            status_label = "critical attention required" if overall_status == "red" else "review recommended"
            status_note = (
                f"Automated audit of {filename} inspected {total_rows} rows and flagged {exceptions_count} exception(s) "
                f"affecting {flagged_rows} distinct row(s), resulting in an overall {overall_status.upper()} status ({status_label}). "
                f"Severity breakdown stands at {high_count} high, {medium_count} medium, and {low_count} low findings, "
                f"concentrated primarily in {col_summary}. "
                "High-severity items such as overdue dates, duplicate identifiers, or over-limit amounts should be resolved prior to sign-off. "
                "Please review the flagged rows table below and execute the recommended remediation steps."
            )
            if parse_warnings:
                status_note += f" Note: {len(parse_warnings)} partial-parse warning(s) were also recorded for malformed inputs."

    recommended_actions = summary_inputs.get("recommended_actions")
    if not isinstance(recommended_actions, list) or not recommended_actions:
        actions: list[str] = []
        rules_hit = {str(e.get("rule", "")).lower() for e in exceptions}
        if high_count > 0:
            actions.append(f"Prioritize and resolve the {high_count} high-severity exception(s) before approving batch processing.")
        if any("duplicate" in r for r in rules_hit):
            actions.append("Deduplicate repeated identifier rows and confirm the authoritative record with the data owner.")
        if any("past" in r or "due" in r for r in rules_hit):
            actions.append("Escalate overdue items to assigned owners and update target or payment dates.")
        if any("blank" in r or "missing" in r for r in rules_hit):
            actions.append("Backfill missing required fields and status values at the source.")
        if parse_warnings:
            actions.append("Inspect and clean malformed row entries flagged in the partial-parse warnings.")
        if not actions:
            actions.append("Archive the validated report and proceed with standard workflow execution.")
        recommended_actions = actions

    return {
        "overall_status": overall_status,
        "total_rows": total_rows,
        "exceptions_count": exceptions_count,
        "status_note": status_note,
        "recommended_actions": recommended_actions,
    }
