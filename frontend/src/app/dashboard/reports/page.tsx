"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/DashboardShell";
import { Button, Notice, Skeleton } from "@/components/analysis/shared";
import { type Report, deleteThing, downloadSavedReport, listReports } from "@/lib/analyses";

export default function ReportsPage() {
  const [reports, setReports] = useState<Report[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<string | null>(null);

  const load = useCallback(() => {
    listReports().then((r) => (setReports(r), setError(null))).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function download(id: string) {
    setBusy(id);
    try {
      await downloadSavedReport(id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Download failed.");
    } finally {
      setBusy(null);
    }
  }

  async function remove(id: string) {
    try {
      await deleteThing(`/api/v1/reports/${id}`);
      setReports((r) => r?.filter((x) => x.id !== id) ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't delete.");
    } finally {
      setConfirm(null);
    }
  }

  return (
    <div className="fade-in">
      <PageHeader title="Saved Reports" description="PDF reports you've generated. Download them again any time." />
      {error && <div className="mb-4"><Notice kind="error">{error}</Notice></div>}
      {!reports && !error && <Skeleton className="h-32" />}
      {reports?.length === 0 && (
        <div className="rounded-2xl border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-500">No reports yet. Open an analysis and use the Export Report tab.</p>
          <Link href="/dashboard/history" className="mt-3 inline-block text-sm font-medium text-brand-600 hover:underline">Go to Analysis History</Link>
        </div>
      )}
      {reports && reports.length > 0 && (
        <ul className="divide-y divide-zinc-200 rounded-2xl border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {reports.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5">
              <div className="min-w-0">
                <p className="font-medium">{r.name}</p>
                <p className="text-xs text-zinc-500">
                  PDF · {new Date(r.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })} ·{" "}
                  <Link href={`/dashboard/analyses/${r.analysis_id}`} className="hover:underline">open analysis</Link>
                </p>
              </div>
              {confirm === r.id ? (
                <span className="flex items-center gap-2 text-sm">
                  <span className="text-zinc-500">Delete this report?</span>
                  <Button variant="danger" onClick={() => remove(r.id)}>Delete</Button>
                  <Button variant="ghost" onClick={() => setConfirm(null)}>Cancel</Button>
                </span>
              ) : (
                <span className="flex gap-1">
                  <Button variant="secondary" disabled={busy === r.id} onClick={() => download(r.id)}>{busy === r.id ? "Downloading…" : "Download"}</Button>
                  <Button variant="ghost" onClick={() => setConfirm(r.id)}>Delete</Button>
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
