"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { PageHeader } from "@/components/DashboardShell";
import { MAX_UPLOAD_MB, checkFile, uploadDataset } from "@/lib/datasets";
import { formatBytes } from "@/lib/format";

type Stage = "idle" | "uploading" | "processing" | "done";

export default function NewAnalysisPage() {
  const router = useRouter();
  const inputRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [stage, setStage] = useState<Stage>("idle");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  function choose(f: File | undefined) {
    if (!f) return;
    setError(checkFile(f));
    setFile(f);
    setStage("idle");
    setProgress(0);
  }

  async function start() {
    if (!file || checkFile(file)) return;
    setError(null);
    setStage("uploading");
    abortRef.current = new AbortController();
    try {
      const dataset = await uploadDataset(
        file,
        (p) => {
          setProgress(p);
          if (p >= 100) setStage("processing");
        },
        abortRef.current.signal,
      );
      setStage("done");
      router.push(`/dashboard/datasets/${dataset.id}`);
    } catch (err) {
      setStage("idle");
      setProgress(0);
      setError(err instanceof Error ? err.message : "Upload failed.");
    }
  }

  const busy = stage === "uploading" || stage === "processing" || stage === "done";

  return (
    <div className="fade-in mx-auto max-w-2xl">
      <PageHeader title="New Analysis" description="Upload a spreadsheet to get started." />

      <div
        role="button"
        tabIndex={0}
        aria-label="Upload area. Drop a file here or press Enter to browse."
        onClick={() => !busy && inputRef.current?.click()}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && !busy && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          if (!busy) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (!busy) choose(e.dataTransfer.files[0]);
        }}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-14 text-center transition-colors ${
          dragging
            ? "border-brand-500 bg-brand-50 dark:bg-brand-500/10"
            : "border-zinc-300 hover:border-brand-500 hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-900"
        } ${busy ? "pointer-events-none opacity-70" : ""}`}
      >
        <svg className="h-10 w-10 text-brand-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
          <path d="M12 16V4m0 0l-4 4m4-4l4 4" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2" strokeLinecap="round" />
        </svg>
        <p className="mt-4 font-medium">Drag and drop your file here</p>
        <p className="mt-1 text-sm text-zinc-500">
          or <span className="font-medium text-brand-600">browse files</span>
        </p>
        <p className="mt-4 text-xs text-zinc-500">
          CSV, XLSX or XLS · up to {MAX_UPLOAD_MB} MB · up to 1,00,000 rows and 200 columns
        </p>
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx,.xls"
          className="hidden"
          onChange={(e) => {
            choose(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      </div>

      {error && (
        <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700 dark:bg-red-500/10 dark:text-red-300">
          {error}
        </p>
      )}

      {file && (
        <div className="mt-6 rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
          <div className="flex items-center justify-between gap-4">
            <div className="min-w-0">
              <p className="truncate font-medium">{file.name}</p>
              <p className="text-sm text-zinc-500">{formatBytes(file.size)}</p>
            </div>
            {stage === "uploading" ? (
              <button
                onClick={() => abortRef.current?.abort()}
                className="rounded-lg px-3 py-2 text-sm text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
              >
                Cancel
              </button>
            ) : (
              !busy && (
                <button
                  onClick={() => {
                    setFile(null);
                    setError(null);
                  }}
                  className="rounded-lg px-3 py-2 text-sm text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
                >
                  Remove
                </button>
              )
            )}
          </div>

          {busy && (
            <div className="mt-4" aria-live="polite">
              <div className="h-2 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                <div
                  className={`h-full rounded-full bg-brand-600 transition-all ${stage === "processing" ? "animate-pulse" : ""}`}
                  style={{ width: `${progress}%` }}
                />
              </div>
              <p className="mt-2 text-sm text-zinc-500">
                {stage === "uploading" && `Uploading… ${progress}%`}
                {stage === "processing" && "Checking and reading your file…"}
                {stage === "done" && "Done! Opening preview…"}
              </p>
            </div>
          )}

          {!busy && (
            <button
              onClick={start}
              disabled={Boolean(error)}
              className="mt-5 w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Upload and preview
            </button>
          )}
        </div>
      )}

      <p className="mt-6 text-xs text-zinc-500">
        Your file is stored privately and only you can see it. The original is never changed — any cleaning later
        happens on a copy. The first upload after a quiet period can take up to a minute while the service wakes up.
      </p>
    </div>
  );
}
