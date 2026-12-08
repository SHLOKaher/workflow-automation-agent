import type {
  ApiErrorPayload,
  HealthResponse,
  RuleDefinition,
  RunDetailResponse,
  RunSummaryItem,
  SampleDatasetInfo,
  UploadPreviewResponse,
} from "./types";

export class ApiRequestError extends Error {
  code: string;
  details?: unknown;
  status: number;

  constructor(payload: ApiErrorPayload, status: number) {
    super(payload.message);
    this.code = payload.code || "REQUEST_FAILED";
    this.details = payload.details;
    this.status = status;
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (res.ok) {
    return (await res.json()) as T;
  }
  let parsed: ApiErrorPayload;
  try {
    const body = await res.json();
    parsed = {
      code: body.code || `HTTP_${res.status}`,
      message: body.message || "Request failed. Please try again.",
      details: body.details,
    };
  } catch {
    parsed = {
      code: `HTTP_${res.status}`,
      message: res.statusText || "Unexpected server response.",
    };
  }
  throw new ApiRequestError(parsed, res.status);
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch("/api/health");
  return handleResponse<HealthResponse>(res);
}

export async function fetchSamples(): Promise<SampleDatasetInfo[]> {
  const res = await fetch("/api/samples");
  const data = await handleResponse<{ samples: SampleDatasetInfo[] }>(res);
  return data.samples;
}

export async function loadSampleDataset(filename: string): Promise<UploadPreviewResponse> {
  const res = await fetch(`/api/samples/${encodeURIComponent(filename)}/load`, {
    method: "POST",
  });
  return handleResponse<UploadPreviewResponse>(res);
}

export async function uploadSpreadsheet(
  file: File,
  sheetName?: string
): Promise<UploadPreviewResponse> {
  const form = new FormData();
  form.append("file", file);
  const query = sheetName ? `?sheet_name=${encodeURIComponent(sheetName)}` : "";
  const res = await fetch(`/api/upload${query}`, {
    method: "POST",
    body: form,
  });
  return handleResponse<UploadPreviewResponse>(res);
}

export async function startAgentRun(params: {
  file_id: string;
  rules: RuleDefinition[];
  sheet_name?: string | null;
  demo_mode?: boolean;
}): Promise<{ run_id: string; status: string; mode: string }> {
  const res = await fetch("/api/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return handleResponse<{ run_id: string; status: string; mode: string }>(res);
}

export async function fetchRunDetail(runId: string): Promise<RunDetailResponse> {
  const res = await fetch(`/api/runs/${encodeURIComponent(runId)}`);
  return handleResponse<RunDetailResponse>(res);
}

export async function fetchRunHistory(): Promise<RunSummaryItem[]> {
  const res = await fetch("/api/runs");
  return handleResponse<RunSummaryItem[]>(res);
}

export async function clearRunHistory(): Promise<{ deleted: number; status: string }> {
  const res = await fetch("/api/runs", { method: "DELETE" });
  return handleResponse<{ deleted: number; status: string }>(res);
}

export async function deleteRunById(runId: string): Promise<{ deleted: string; status: string }> {
  const res = await fetch(`/api/runs/${encodeURIComponent(runId)}`, { method: "DELETE" });
  return handleResponse<{ deleted: string; status: string }>(res);
}

export function getExportUrl(runId: string, format: "pdf" | "csv" | "json"): string {
  return `/api/runs/${encodeURIComponent(runId)}/export?format=${format}`;
}
