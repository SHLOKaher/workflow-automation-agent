from typing import Any, Literal, Optional, Union
from pydantic import BaseModel, Field, field_validator


Severity = Literal["low", "medium", "high"]
OverallStatus = Literal["green", "amber", "red"]
RuleOperator = Literal[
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
]


class ErrorResponse(BaseModel):
    code: str
    message: str
    details: Optional[Any] = None


class RuleDefinition(BaseModel):
    id: Optional[str] = None
    column: str = Field(..., min_length=1, description="Target column name or '*' for multi-column checks")
    operator: RuleOperator
    value: Optional[Union[str, float, int]] = None
    severity: Severity = "medium"
    description: Optional[str] = None

    @field_validator("column")
    @classmethod
    def strip_column(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Column name cannot be empty")
        return cleaned


class ExceptionItem(BaseModel):
    row: int = Field(..., ge=1, description="1-based data row index")
    column: str = Field(..., min_length=1)
    rule: str = Field(..., min_length=1)
    severity: Severity
    explanation: str = Field(..., min_length=1)


class StatusReport(BaseModel):
    overall_status: OverallStatus
    total_rows: int = Field(..., ge=0)
    exceptions_count: int = Field(..., ge=0)
    exceptions: list[ExceptionItem] = Field(default_factory=list)
    status_note: str = Field(..., min_length=10)
    recommended_actions: list[str] = Field(default_factory=list)


class ToolTraceItem(BaseModel):
    step: int
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)
    duration_ms: float
    status: Literal["success", "error"]
    timestamp: str


class UploadPreviewResponse(BaseModel):
    file_id: str
    filename: str
    file_type: str
    size_bytes: int
    sheet_names: list[str] = Field(default_factory=list)
    active_sheet: Optional[str] = None
    columns: list[str] = Field(default_factory=list)
    dtypes: dict[str, str] = Field(default_factory=dict)
    total_rows: int
    preview_rows: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    suggested_rules: list[RuleDefinition] = Field(default_factory=list)


class RunRequest(BaseModel):
    file_id: str = Field(..., min_length=1)
    rules: list[Union[RuleDefinition, str]] = Field(default_factory=list)
    sheet_name: Optional[str] = None
    demo_mode: Optional[bool] = None


class RunStartResponse(BaseModel):
    run_id: str
    status: Literal["pending", "running", "completed", "failed"]


class RunSummaryItem(BaseModel):
    run_id: str
    file_id: str
    filename: str
    created_at: str
    status: Literal["pending", "running", "completed", "failed"]
    mode: Literal["gemini", "demo", "fallback"]
    model_name: str
    overall_status: Optional[OverallStatus] = None
    total_rows: int = 0
    exceptions_count: int = 0


class RunDetailResponse(BaseModel):
    run_id: str
    file_id: str
    filename: str
    created_at: str
    status: Literal["pending", "running", "completed", "failed"]
    mode: Literal["gemini", "demo", "fallback"]
    model_name: str
    rules: list[RuleDefinition] = Field(default_factory=list)
    report: Optional[StatusReport] = None
    trace: list[ToolTraceItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[ErrorResponse] = None
    preview_rows: list[dict[str, Any]] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
