export type Severity = "low" | "medium" | "high";
export type OverallStatus = "green" | "amber" | "red";

export type RuleOperator =
  | "gt"
  | "gte"
  | "lt"
  | "lte"
  | "eq"
  | "neq"
  | "is_blank"
  | "not_blank"
  | "in_past"
  | "in_future"
  | "duplicate"
  | "missing_required"
  | "contains"
  | "regex";

export interface RuleDefinition {
  id?: string;
  column: string;
  operator: RuleOperator;
  value?: string | number | null;
  severity: Severity;
  description?: string | null;
}

export interface ExceptionItem {
  row: number;
  column: string;
  rule: string;
  severity: Severity;
  explanation: string;
}

export interface StatusReport {
  overall_status: OverallStatus;
  total_rows: number;
  exceptions_count: number;
  exceptions: ExceptionItem[];
  status_note: string;
  recommended_actions: string[];
}

export interface ToolTraceItem {
  step: number;
  tool_name: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
  duration_ms: number;
  status: "success" | "error";
  timestamp: string;
}

export interface UploadPreviewResponse {
  file_id: string;
  filename: string;
  file_type: string;
  size_bytes: number;
  sheet_names: string[];
  active_sheet: string | null;
  columns: string[];
  dtypes: Record<string, string>;
  total_rows: number;
  preview_rows: Record<string, unknown>[];
  warnings: string[];
  suggested_rules: RuleDefinition[];
}

export interface SampleDatasetInfo {
  filename: string;
  size_bytes: number;
  file_type: string;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: Record<string, unknown> | unknown;
}

export interface RunSummaryItem {
  run_id: string;
  file_id: string;
  filename: string;
  created_at: string;
  status: "pending" | "running" | "completed" | "failed";
  mode: "gemini" | "demo" | "fallback";
  model_name: string;
  overall_status: OverallStatus | null;
  total_rows: number;
  exceptions_count: number;
}

export interface RunDetailResponse {
  run_id: string;
  file_id: string;
  filename: string;
  created_at: string;
  status: "pending" | "running" | "completed" | "failed";
  mode: "gemini" | "demo" | "fallback";
  model_name: string;
  rules: RuleDefinition[];
  report: StatusReport | null;
  trace: ToolTraceItem[];
  warnings: string[];
  error: ApiErrorPayload | null;
  preview_rows: Record<string, unknown>[];
  columns: string[];
}

export interface HealthResponse {
  status: string;
  gemini_configured: boolean;
  demo_mode_default: boolean;
  model_name: string;
  max_upload_mb: number;
  max_agent_iterations: number;
}

export interface ToastMessage {
  id: string;
  type: "error" | "success" | "warning" | "info";
  title: string;
  message: string;
  code?: string;
  onRetry?: () => void;
}
