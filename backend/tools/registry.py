from typing import Any, Callable

from google.genai import types

from backend.app.errors import AppError
from backend.tools.spreadsheet import (
    detect_exceptions_tool,
    read_spreadsheet_tool,
    write_status_note_tool,
)


def get_gemini_tool_declarations() -> list[types.FunctionDeclaration]:
    """JSON-schema tool definitions passed to Gemini native function calling."""
    return [
        types.FunctionDeclaration(
            name="read_spreadsheet",
            description="Reads the uploaded CSV or Excel spreadsheet and returns column names, row count, data types, sample rows, and any partial-parse warnings.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "file_id": {
                        "type": "string",
                        "description": "The unique ID of the uploaded spreadsheet file.",
                    },
                    "sheet_name": {
                        "type": "string",
                        "description": "Optional Excel worksheet name to inspect.",
                    },
                },
                "required": ["file_id"],
            },
        ),
        types.FunctionDeclaration(
            name="detect_exceptions",
            description="Evaluates validation rules against the spreadsheet and returns flagged rows with row number, column, rule violated, severity (low/medium/high), and reason.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "file_id": {
                        "type": "string",
                        "description": "The unique ID of the uploaded spreadsheet file.",
                    },
                    "sheet_name": {
                        "type": "string",
                        "description": "Optional Excel worksheet name.",
                    },
                    "rules": {
                        "type": "array",
                        "description": "List of validation rules to evaluate. Each rule can be a rule object or a rule string.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "column": {"type": "string", "description": "Column name or '*' for row-level rules"},
                                "operator": {
                                    "type": "string",
                                    "enum": [
                                        "gt",
                                        "gte",
                                        "lt",
                                        "lte",
                                        "eq",
                                        "neq",
                                        "is_blank",
                                        "not_blank",
                                        "in_past",
                                        "in_future",
                                        "duplicate",
                                        "missing_required",
                                        "contains",
                                        "regex",
                                    ],
                                },
                                "value": {"type": ["string", "number", "null"]},
                                "severity": {"type": "string", "enum": ["low", "medium", "high"]},
                                "description": {"type": "string"},
                            },
                            "required": ["column", "operator"],
                        },
                    },
                },
                "required": ["file_id", "rules"],
            },
        ),
        types.FunctionDeclaration(
            name="write_status_note",
            description="Generates and validates a structured 3-6 sentence executive status note and recommended actions from the exception summary inputs.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "summary_inputs": {
                        "type": "object",
                        "description": "Aggregated summary containing filename, total_rows, exceptions_count, exceptions, parse_warnings, and optional draft_note.",
                        "properties": {
                            "filename": {"type": "string"},
                            "total_rows": {"type": "integer"},
                            "exceptions_count": {"type": "integer"},
                            "overall_status": {"type": "string", "enum": ["green", "amber", "red"]},
                            "draft_note": {"type": "string"},
                            "recommended_actions": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "parse_warnings": {
                                "type": "array",
                                "items": {"type": "string"},
                            },
                            "exceptions": {
                                "type": "array",
                                "items": {"type": "object"},
                            },
                        },
                        "required": ["total_rows", "exceptions_count"],
                    }
                },
                "required": ["summary_inputs"],
            },
        ),
    ]


TOOL_HANDLERS: dict[str, Callable[..., dict[str, Any]]] = {
    "read_spreadsheet": read_spreadsheet_tool,
    "detect_exceptions": detect_exceptions_tool,
    "write_status_note": write_status_note_tool,
}


def execute_tool(tool_name: str, arguments: Any, upload_dir: str | None = None) -> tuple[dict[str, Any], bool]:
    """
    Executes a named tool safely.
    Returns (result_dict, is_error). Never raises unhandled exceptions to the agent loop
    so malformed args or unknown tool names are returned to the LLM to self-correct.
    """
    if tool_name not in TOOL_HANDLERS:
        return {
            "error": True,
            "code": "UNKNOWN_TOOL",
            "message": f"Unknown tool '{tool_name}'. Available tools: {', '.join(TOOL_HANDLERS.keys())}.",
        }, True

    if not isinstance(arguments, dict):
        return {
            "error": True,
            "code": "MALFORMED_ARGUMENTS",
            "message": f"Tool '{tool_name}' expects a JSON object of arguments, got {type(arguments).__name__}.",
        }, True

    try:
        if tool_name == "read_spreadsheet":
            file_id = arguments.get("file_id")
            if not file_id or not isinstance(file_id, str):
                return {
                    "error": True,
                    "code": "MALFORMED_ARGUMENTS",
                    "message": "read_spreadsheet requires a non-empty string 'file_id'.",
                }, True
            return read_spreadsheet_tool(
                file_id=file_id,
                sheet_name=arguments.get("sheet_name"),
                upload_dir=upload_dir,
            ), False

        if tool_name == "detect_exceptions":
            file_id = arguments.get("file_id")
            rules = arguments.get("rules")
            if not file_id or not isinstance(file_id, str):
                return {
                    "error": True,
                    "code": "MALFORMED_ARGUMENTS",
                    "message": "detect_exceptions requires a non-empty string 'file_id'.",
                }, True
            if rules is None or not isinstance(rules, list):
                return {
                    "error": True,
                    "code": "MALFORMED_ARGUMENTS",
                    "message": "detect_exceptions requires 'rules' as a list of rule objects or strings.",
                }, True
            return detect_exceptions_tool(
                file_id=file_id,
                rules=rules,
                sheet_name=arguments.get("sheet_name"),
                upload_dir=upload_dir,
            ), False

        if tool_name == "write_status_note":
            summary_inputs = arguments.get("summary_inputs")
            if not isinstance(summary_inputs, dict):
                return {
                    "error": True,
                    "code": "MALFORMED_ARGUMENTS",
                    "message": "write_status_note requires 'summary_inputs' as an object.",
                }, True
            return write_status_note_tool(summary_inputs=summary_inputs), False

    except AppError as exc:
        return {
            "error": True,
            "code": exc.code,
            "message": exc.message,
            "details": exc.details,
        }, True
    except Exception as exc:
        return {
            "error": True,
            "code": "TOOL_EXECUTION_ERROR",
            "message": f"Unexpected error running '{tool_name}': {exc}",
        }, True

    return {"error": True, "code": "UNKNOWN_ERROR", "message": "Tool failed."}, True
