import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from google import genai
from google.genai import types
from pydantic import ValidationError

from backend.agent.fallback import run_deterministic_agent
from backend.app.config import Settings, get_settings
from backend.app.errors import AppError
from backend.app.logging_config import get_logger, log_event
from backend.schemas.models import RuleDefinition, StatusReport, ToolTraceItem
from backend.tools.registry import execute_tool, get_gemini_tool_declarations

logger = get_logger(__name__)

TraceCallback = Optional[Callable[[str, dict[str, Any]], None]]


def _emit(cb: TraceCallback, event_type: str, payload: dict[str, Any]) -> None:
    if cb is not None:
        cb(event_type, payload)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_retryable_llm_error(exc: Exception) -> bool:
    text = str(exc).lower()
    retry_signals = ("429", "rate limit", "resource_exhausted", "quota", "timeout", "timed out", "503", "502", "500", "unavailable")
    return any(sig in text for sig in retry_signals)


class WorkflowAgent:
    """
    Orchestrates the Gemini tool-calling loop, structured-output validation with retries,
    exponential backoff on transient API errors, and deterministic fallback.
    """

    def __init__(self, settings: Optional[Settings] = None, client: Optional[Any] = None) -> None:
        self.settings = settings or get_settings()
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        return genai.Client(api_key=self.settings.gemini_api_key)

    def _call_gemini_with_backoff(
        self,
        contents: list[Any],
        config: types.GenerateContentConfig,
    ) -> Any:
        client = self._get_client()
        max_attempts = 3
        delay = 0.75
        last_exc: Optional[Exception] = None

        for attempt in range(1, max_attempts + 1):
            try:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(
                        client.models.generate_content,
                        model=self.settings.gemini_model,
                        contents=contents,
                        config=config,
                    )
                    return future.result(timeout=self.settings.llm_timeout_seconds)
            except FuturesTimeoutError as exc:
                last_exc = TimeoutError(
                    f"Gemini request timed out after {self.settings.llm_timeout_seconds}s (attempt {attempt}/{max_attempts})."
                )
                log_event(logger, logging.WARNING, "LLM timeout", attempt=attempt, model=self.settings.gemini_model)
            except Exception as exc:
                last_exc = exc
                log_event(
                    logger,
                    logging.WARNING,
                    "LLM call failed",
                    attempt=attempt,
                    error=str(exc),
                    retryable=_is_retryable_llm_error(exc),
                )
                if not _is_retryable_llm_error(exc):
                    raise

            if attempt < max_attempts:
                time.sleep(delay)
                delay *= 2

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("LLM call failed without exception details")

    def run(
        self,
        file_id: str,
        rules: list[RuleDefinition],
        sheet_name: Optional[str] = None,
        demo_mode: Optional[bool] = None,
        upload_dir: Optional[str] = None,
        on_event: TraceCallback = None,
    ) -> tuple[StatusReport, list[ToolTraceItem], list[str], str]:
        """
        Runs the agent workflow.
        Returns (report, trace, warnings, mode) where mode in {'gemini', 'demo', 'fallback'}.
        """
        use_demo = demo_mode if demo_mode is not None else self.settings.demo_mode

        if use_demo or not self.settings.has_valid_api_key:
            reason = None if use_demo else "GEMINI_API_KEY is not configured; running in deterministic demo fallback mode."
            mode = "demo" if use_demo else "fallback"
            _emit(on_event, "agent_status", {"message": "Running deterministic tool pipeline...", "mode": mode})
            report, trace, warnings = run_deterministic_agent(
                file_id=file_id,
                rules=rules,
                sheet_name=sheet_name,
                upload_dir=upload_dir,
                on_event=on_event,
                reason_warning=reason,
            )
            return report, trace, warnings, mode

        trace: list[ToolTraceItem] = []
        warnings: list[str] = []
        rules_payload = [r.model_dump() for r in rules]

        system_instruction = (
            "You are a meticulous Workflow Automation Agent auditing spreadsheets. "
            "You have three tools: read_spreadsheet, detect_exceptions, and write_status_note. "
            "Always inspect the spreadsheet first with read_spreadsheet, then run detect_exceptions with the provided rules "
            "(or sensible defaults if none were provided), and finally call write_status_note to compose the status summary. "
            "If a tool returns an error (such as MISSING_COLUMN or MALFORMED_ARGUMENTS), examine the error details and self-correct if possible, "
            "or stop and explain the exact missing column and suggested matches clearly."
        )

        user_prompt = (
            f"Audit spreadsheet file_id='{file_id}'"
            + (f" (sheet_name='{sheet_name}')" if sheet_name else "")
            + f".\nRules to enforce:\n{json.dumps(rules_payload, indent=2)}\n\n"
            "Execute the necessary tools in sequence and summarize your findings."
        )

        conversation: list[Any] = [types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)])]
        tool_config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=[types.Tool(function_declarations=get_gemini_tool_declarations())],
            temperature=0.1,
        )

        last_detect_result: Optional[dict[str, Any]] = None
        last_read_result: Optional[dict[str, Any]] = None
        step_counter = 0

        try:
            _emit(on_event, "agent_status", {"message": f"Starting Gemini agent ({self.settings.gemini_model})...", "mode": "gemini"})

            for iteration in range(1, self.settings.max_agent_iterations + 1):
                _emit(on_event, "agent_thinking", {"iteration": iteration, "max_iterations": self.settings.max_agent_iterations})
                response = self._call_gemini_with_backoff(conversation, tool_config)

                function_calls = getattr(response, "function_calls", None) or []
                candidates = getattr(response, "candidates", None) or []
                if candidates and getattr(candidates[0], "content", None):
                    conversation.append(candidates[0].content)

                if not function_calls:
                    log_event(logger, logging.INFO, "Agent finished tool loop", iteration=iteration, total_tools=len(trace))
                    break

                response_parts: list[types.Part] = []
                for fc in function_calls:
                    step_counter += 1
                    tool_name = getattr(fc, "name", "") or "unknown_tool"
                    raw_args = getattr(fc, "args", {}) or {}
                    args = dict(raw_args) if isinstance(raw_args, dict) else raw_args

                    _emit(on_event, "tool_start", {"step": step_counter, "tool_name": tool_name, "arguments": args})
                    t0 = time.perf_counter()
                    tool_result, is_error = execute_tool(tool_name, args, upload_dir=upload_dir)
                    dur = round((time.perf_counter() - t0) * 1000, 2)

                    if not is_error:
                        if tool_name == "read_spreadsheet":
                            last_read_result = tool_result
                            for w in tool_result.get("parse_warnings") or []:
                                if w not in warnings:
                                    warnings.append(w)
                        elif tool_name == "detect_exceptions":
                            last_detect_result = tool_result
                            for w in tool_result.get("parse_warnings") or []:
                                if w not in warnings:
                                    warnings.append(w)

                    trace_item = ToolTraceItem(
                        step=step_counter,
                        tool_name=tool_name,
                        arguments=args if isinstance(args, dict) else {"raw": str(args)},
                        result=tool_result,
                        duration_ms=dur,
                        status="error" if is_error else "success",
                        timestamp=_now_iso(),
                    )
                    trace.append(trace_item)
                    _emit(on_event, "tool_end", trace_item.model_dump())

                    response_parts.append(
                        types.Part.from_function_response(
                            name=tool_name,
                            response=tool_result,
                        )
                    )

                conversation.append(types.Content(role="user", parts=response_parts))
            else:
                warnings.append(
                    f"Agent reached max tool-loop iteration limit ({self.settings.max_agent_iterations})."
                )

            # Check if an unrecoverable column/file error occurred with no successful detect_exceptions
            if last_detect_result is None:
                for t in reversed(trace):
                    if t.status == "error" and t.result.get("code") in {"MISSING_COLUMN", "FILE_NOT_FOUND", "EMPTY_FILE", "CORRUPT_FILE", "SHEET_NOT_FOUND"}:
                        raise AppError(
                            code=t.result["code"],
                            message=t.result["message"],
                            details=t.result.get("details"),
                            status_code=422 if t.result["code"] == "MISSING_COLUMN" else 400,
                        )

            # Request structured JSON StatusReport with up to 3 Pydantic validation retries
            report = self._request_structured_report(
                conversation=conversation,
                on_event=on_event,
            )
            return report, trace, warnings, "gemini"

        except AppError:
            raise
        except Exception as exc:
            log_event(logger, logging.WARNING, "Falling back to deterministic agent", error=str(exc))
            fallback_reason = f"Gemini execution failed ({type(exc).__name__}: {exc}). Used deterministic rule-based fallback."
            _emit(on_event, "agent_status", {"message": "Falling back to deterministic rule-based report...", "mode": "fallback"})

            # If we already have a clean detect_exceptions result, synthesize deterministically without repeating failed steps
            if last_detect_result is not None and last_read_result is not None:
                from backend.tools.spreadsheet import write_status_note_tool
                from backend.schemas.models import ExceptionItem

                note_args = {
                    "summary_inputs": {
                        "filename": last_read_result.get("filename"),
                        "total_rows": last_detect_result.get("total_rows", 0),
                        "exceptions_count": last_detect_result.get("exceptions_count", 0),
                        "exceptions": last_detect_result.get("exceptions", []),
                        "parse_warnings": warnings,
                    }
                }
                step_counter += 1
                _emit(on_event, "tool_start", {"step": step_counter, "tool_name": "write_status_note", "arguments": note_args})
                t0 = time.perf_counter()
                note_res, _ = execute_tool("write_status_note", note_args, upload_dir=upload_dir)
                dur = round((time.perf_counter() - t0) * 1000, 2)
                item = ToolTraceItem(
                    step=step_counter,
                    tool_name="write_status_note",
                    arguments=note_args,
                    result=note_res,
                    duration_ms=dur,
                    status="success",
                    timestamp=_now_iso(),
                )
                trace.append(item)
                _emit(on_event, "tool_end", item.model_dump())

                excs = [ExceptionItem(**e) for e in last_detect_result.get("exceptions", [])]
                report = StatusReport(
                    overall_status=note_res["overall_status"],
                    total_rows=last_detect_result["total_rows"],
                    exceptions_count=len(excs),
                    exceptions=excs,
                    status_note=note_res["status_note"],
                    recommended_actions=note_res.get("recommended_actions", []),
                )
                warnings.append(fallback_reason)
                return report, trace, warnings, "fallback"

            report, fb_trace, fb_warnings = run_deterministic_agent(
                file_id=file_id,
                rules=rules,
                sheet_name=sheet_name,
                upload_dir=upload_dir,
                on_event=on_event,
                existing_trace=trace,
                reason_warning=fallback_reason,
            )
            for w in fb_warnings:
                if w not in warnings:
                    warnings.append(w)
            return report, fb_trace, warnings, "fallback"

    def _request_structured_report(
        self,
        conversation: list[Any],
        on_event: TraceCallback = None,
    ) -> StatusReport:
        structured_prompt = (
            "Now return the final StatusReport as strictly valid JSON matching the StatusReport schema: "
            "{overall_status: 'green'|'amber'|'red', total_rows: int, exceptions_count: int, "
            "exceptions: [{row, column, rule, severity, explanation}], status_note: string (3-6 concise sentences), "
            "recommended_actions: [string]}. Use exact numbers and rows from the tool outputs."
        )
        working_conv = list(conversation) + [
            types.Content(role="user", parts=[types.Part.from_text(text=structured_prompt)])
        ]

        structured_config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=StatusReport,
            temperature=0.0,
        )

        last_err: Optional[Exception] = None
        for attempt in range(1, 4):
            _emit(on_event, "agent_status", {"message": f"Validating structured StatusReport (attempt {attempt}/3)...", "mode": "gemini"})
            response = self._call_gemini_with_backoff(working_conv, structured_config)
            raw_text = (getattr(response, "text", None) or "").strip()
            try:
                return StatusReport.model_validate_json(raw_text)
            except (ValidationError, ValueError) as exc:
                last_err = exc
                log_event(
                    logger,
                    logging.WARNING,
                    "Structured output validation failed",
                    attempt=attempt,
                    error=str(exc),
                )
                working_conv.append(types.Content(role="model", parts=[types.Part.from_text(text=raw_text or "{}")]))
                working_conv.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_text(
                                text=f"Your JSON failed Pydantic StatusReport validation with error:\n{exc}\nPlease fix and output ONLY valid JSON matching the schema."
                            )
                        ],
                    )
                )

        raise ValueError(f"LLM failed structured output validation after 3 attempts: {last_err}")
