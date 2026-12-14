import { API_URL, ApiError, apiFetch } from "@/lib/api";
import type { Dataset } from "@/lib/datasets";
import { getSupabase } from "@/lib/supabase/client";

export type ChartType = "bar" | "line" | "area" | "pie" | "donut" | "histogram" | "scatter" | "box";
export type Agg = "sum" | "mean" | "count" | "median" | "min" | "max";

export type ChartSpec = {
  type: ChartType;
  x?: string;
  y?: string;
  agg?: Agg;
  title?: string;
  sort?: "value_desc" | "value_asc" | "label";
  limit?: number;
  why?: string;
};

export type ChartPoint = {
  label?: string;
  value?: number | null;
  x?: number;
  y?: number;
  min?: number;
  q1?: number;
  median?: number;
  q3?: number;
  max?: number;
  outliers?: number;
};

export type ChartResult = {
  spec: ChartSpec;
  title: string;
  points: ChartPoint[];
  note?: string | null;
  error?: string;
  correlation?: number | null;
  x_is_time?: boolean;
};

export type Filters = {
  categories?: Record<string, string[]>;
  date_column?: string;
  date_from?: string;
  date_to?: string;
};

export type Version = {
  id: string;
  dataset_id: string;
  version_number: number;
  parent_version_id: string | null;
  transformation_log: { description: string; op: Record<string, unknown> }[];
  created_at: string;
};

export type NumericSummary = {
  count: number;
  min: number | null;
  max: number | null;
  mean: number | null;
  median: number | null;
  std: number | null;
  outliers?: number;
};

export type Profile = {
  row_count: number;
  column_count: number;
  column_types: Record<string, string>;
  missing_values: Record<string, number>;
  total_missing: number;
  duplicate_rows: number;
  unique_values: Record<string, number>;
  numeric_summary: Record<string, NumericSummary>;
  categorical_summary: Record<string, { unique: number; top_values: { value: string; count: number }[]; most_common: string | null; least_common: string | null }>;
  warnings: string[];
};

export type Analysis = {
  id: string;
  name: string;
  status: string;
  dataset_version_id: string;
  created_at: string;
  updated_at: string;
  dataset: Dataset;
  version: Version;
  columns: { name: string; type: string }[];
  profile: Profile;
  recommended: ChartSpec[];
  filter_options: { categories: Record<string, string[]>; dates: Record<string, { min: string; max: string }> };
  dashboard: { charts: ChartSpec[]; filters?: Filters };
  ai_enabled: boolean;
};

export type AnalysisListItem = {
  id: string;
  name: string;
  status: string;
  created_at: string;
  updated_at: string;
  dataset_id: string | null;
  file_name: string | null;
  version_number: number | null;
};

export type Kpi = { label: string; value: number | string | null; format: "number" | "text"; detail?: number };

export type Suggestion = {
  id: string;
  title: string;
  issue: string;
  severity: "high" | "medium" | "low";
  explanation: string;
  operation: CleaningOp;
  alternatives?: CleaningOp[];
};

export type CleaningOp = { op: string; column?: string; strategy?: string; value?: string; case?: string };

export type Insight = { category: string; title: string; text: string; fact_ids: string[]; important: boolean };
export type InsightResult = {
  items: Insight[];
  source: "ai" | "rules";
  facts: { id: string; category: string; text: string }[];
  generated_at: string;
  note?: string | null;
};

export type ChatMessage = {
  id?: string;
  role: "user" | "assistant";
  content: string;
  evidence_json?: {
    evidence?: string[];
    chart?: { type: ChartType; title: string; points: ChartPoint[] } | null;
    supported?: boolean;
    understood_by?: "ai" | "rules";
  } | null;
  created_at?: string;
  remaining_today?: number;
};

export type Report = { id: string; analysis_id: string; name: string; format: string; status: string; created_at: string };

const json = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const createAnalysis = (datasetId: string, name?: string) =>
  apiFetch<AnalysisListItem>("/api/v1/analyses", json({ dataset_id: datasetId, name }));
export const listAnalyses = () => apiFetch<AnalysisListItem[]>("/api/v1/analyses");
export const getAnalysis = (id: string) => apiFetch<Analysis>(`/api/v1/analyses/${id}`);
export const renameAnalysis = (id: string, name: string) =>
  apiFetch<{ id: string; name: string }>(`/api/v1/analyses/${id}`, { method: "PATCH", body: JSON.stringify({ name }) });
export const dashboardData = (id: string, charts: ChartSpec[], filters: Filters) =>
  apiFetch<{ kpis: Kpi[]; charts: ChartResult[]; rows: number; total_rows: number }>(
    `/api/v1/analyses/${id}/dashboard-data`,
    json({ charts, filters }),
  );
export const chartData = (id: string, spec: ChartSpec, filters?: Filters) =>
  apiFetch<ChartResult>(`/api/v1/analyses/${id}/chart`, json({ spec, filters }));
export const saveDashboard = (id: string, charts: ChartSpec[], filters: Filters) =>
  apiFetch(`/api/v1/analyses/${id}/dashboard`, { method: "PUT", body: JSON.stringify({ charts, filters }) });
export const getInsights = (id: string, refresh = false) =>
  apiFetch<InsightResult>(`/api/v1/analyses/${id}/insights`, json({ refresh }));
export const listMessages = (id: string) => apiFetch<ChatMessage[]>(`/api/v1/analyses/${id}/messages`);
export const askQuestion = (id: string, question: string) =>
  apiFetch<ChatMessage>(`/api/v1/analyses/${id}/questions`, json({ question }));
export const getProfile = (datasetId: string) =>
  apiFetch<{ version: Version; profile: Profile; suggestions: Suggestion[] }>(`/api/v1/datasets/${datasetId}/profile`);
export const previewCleaning = (datasetId: string, operations: CleaningOp[]) =>
  apiFetch<{ summary: Record<string, number>; columns: string[]; sample: unknown[][]; steps: string[] }>(
    `/api/v1/datasets/${datasetId}/clean/preview`,
    json({ operations }),
  );
export const applyCleaning = (datasetId: string, operations: CleaningOp[], analysisId: string) =>
  apiFetch<{ version: Version; summary: Record<string, number> }>(
    `/api/v1/datasets/${datasetId}/clean`,
    json({ operations, analysis_id: analysisId }),
  );
export const listReports = () => apiFetch<Report[]>("/api/v1/reports");

async function authHeader(): Promise<Record<string, string>> {
  const { data } = await getSupabase().auth.getSession();
  return data.session ? { Authorization: `Bearer ${data.session.access_token}` } : {};
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

function filenameFrom(res: Response, fallback: string) {
  const match = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "");
  return match?.[1] ?? fallback;
}

async function download(path: string, init: RequestInit, fallback: string) {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { ...(await authHeader()), ...(init.body ? { "Content-Type": "application/json" } : {}) },
  });
  if (!res.ok) {
    let message = `Download failed (${res.status})`;
    try {
      message = (await res.json())?.error?.message ?? message;
    } catch {}
    throw new ApiError(res.status, message);
  }
  saveBlob(await res.blob(), filenameFrom(res, fallback));
}

export const downloadReport = (analysisId: string, title: string) =>
  download(`/api/v1/analyses/${analysisId}/reports`, { method: "POST", body: JSON.stringify({ title }) }, "report.pdf");
export const downloadSavedReport = (reportId: string) =>
  download(`/api/v1/reports/${reportId}/download`, { method: "GET" }, "report.pdf");
export const downloadCleanedCsv = (datasetId: string, versionId?: string) =>
  download(
    `/api/v1/datasets/${datasetId}/export.csv${versionId ? `?version_id=${versionId}` : ""}`,
    { method: "GET" },
    "data.csv",
  );

export async function deleteThing(path: string): Promise<void> {
  const res = await fetch(`${API_URL}${path}`, { method: "DELETE", headers: await authHeader() });
  if (!res.ok && res.status !== 404) throw new ApiError(res.status, "Couldn't delete this.");
}
