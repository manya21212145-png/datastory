import { API_URL, ApiError, apiFetch } from "@/lib/api";
import { getSupabase } from "@/lib/supabase/client";

export type Dataset = {
  id: string;
  file_name: string;
  file_type: "csv" | "xlsx" | "xls";
  size_bytes: number;
  row_count: number | null;
  column_count: number | null;
  status: string;
  created_at: string;
};

export type Preview = {
  dataset: Dataset;
  columns: { name: string; type: string }[];
  rows: (string | number | boolean | null)[][];
  row_numbers: number[];
  page: number;
  page_size: number;
  total_rows: number;
  total_pages: number;
  search: string;
};

export const MAX_UPLOAD_MB = 20;
export const ALLOWED_EXTENSIONS = [".csv", ".xlsx", ".xls"];

/** Quick checks in the browser; the server checks everything again. */
export function checkFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext))) {
    return "Please choose a CSV, XLSX or XLS file.";
  }
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) return `This file is larger than ${MAX_UPLOAD_MB} MB.`;
  return null;
}

/** Upload with progress (fetch can't report upload progress, XMLHttpRequest can). */
export async function uploadDataset(
  file: File,
  onProgress: (percent: number) => void,
  signal?: AbortSignal,
): Promise<Dataset> {
  const { data } = await getSupabase().auth.getSession();
  const token = data.session?.access_token;
  const form = new FormData();
  form.append("file", file);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/api/v1/datasets`);
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      let body: { error?: { message?: string } } & Partial<Dataset> = {};
      try {
        body = JSON.parse(xhr.responseText);
      } catch {}
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as Dataset);
      else reject(new ApiError(xhr.status, body?.error?.message ?? `Upload failed (${xhr.status})`));
    };
    xhr.onerror = () =>
      reject(new ApiError(0, "Couldn't reach the analysis service. It may be waking up — try again in a minute."));
    xhr.onabort = () => reject(new ApiError(0, "Upload cancelled."));
    signal?.addEventListener("abort", () => xhr.abort());
    xhr.send(form);
  });
}

export const listDatasets = () => apiFetch<Dataset[]>("/api/v1/datasets");

export function getPreview(id: string, page: number, pageSize: number, search: string) {
  const q = new URLSearchParams({ page: String(page), page_size: String(pageSize), search });
  return apiFetch<Preview>(`/api/v1/datasets/${id}/preview?${q}`);
}

export async function deleteDataset(id: string): Promise<void> {
  const { data } = await getSupabase().auth.getSession();
  const res = await fetch(`${API_URL}/api/v1/datasets/${id}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${data.session?.access_token ?? ""}` },
  });
  if (!res.ok && res.status !== 404) throw new ApiError(res.status, "Couldn't delete this dataset.");
}
