"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/DashboardShell";
import { Button, Notice, Skeleton } from "@/components/analysis/shared";
import { type AnalysisListItem, deleteThing, listAnalyses, renameAnalysis } from "@/lib/analyses";
import { formatDate } from "@/lib/format";

export default function HistoryPage() {
  const [items, setItems] = useState<AnalysisListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [confirm, setConfirm] = useState<string | null>(null);

  const load = useCallback(() => {
    listAnalyses().then((d) => (setItems(d), setError(null))).catch((e: Error) => setError(e.message));
  }, []);
  useEffect(load, [load]);

  async function rename(id: string) {
    const n = name.trim();
    setEditing(null);
    if (!n) return;
    try {
      await renameAnalysis(id, n);
      setItems((list) => list?.map((a) => (a.id === id ? { ...a, name: n } : a)) ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't rename.");
    }
  }

  async function remove(id: string) {
    try {
      await deleteThing(`/api/v1/analyses/${id}`);
      setItems((list) => list?.filter((a) => a.id !== id) ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't delete.");
    } finally {
      setConfirm(null);
    }
  }

  return (
    <div className="fade-in">
      <PageHeader title="Analysis History" description="Reopen, rename or delete your analyses." />
      {error && <div className="mb-4"><Notice kind="error">{error} <button onClick={load} className="underline">Try again</button></Notice></div>}
      {!items && !error && <div className="space-y-3"><Skeleton className="h-16" /><Skeleton className="h-16" /></div>}
      {items?.length === 0 && (
        <div className="rounded-2xl border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-500">No analyses yet. Open a dataset and click “Continue to analysis”.</p>
          <Link href="/dashboard/datasets" className="mt-3 inline-block text-sm font-medium text-brand-600 hover:underline">Go to My Datasets</Link>
        </div>
      )}
      {items && items.length > 0 && (
        <ul className="divide-y divide-zinc-200 rounded-2xl border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {items.map((a) => (
            <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5">
              <div className="min-w-0">
                {editing === a.id ? (
                  <input autoFocus value={name} onChange={(e) => setName(e.target.value)} onBlur={() => rename(a.id)}
                    onKeyDown={(e) => e.key === "Enter" && rename(a.id)} aria-label="New name"
                    className="rounded-lg border border-zinc-300 bg-white px-2 py-1 text-sm dark:border-zinc-700 dark:bg-zinc-950" />
                ) : (
                  <Link href={`/dashboard/analyses/${a.id}`} className="font-medium hover:text-brand-600">{a.name}</Link>
                )}
                <p className="text-xs text-zinc-500">
                  {a.file_name} · {a.version_number && a.version_number > 1 ? `cleaned v${a.version_number}` : "original data"} · updated {formatDate(a.updated_at)} · created {formatDate(a.created_at)}
                </p>
              </div>
              {confirm === a.id ? (
                <span className="flex items-center gap-2 text-sm">
                  <span className="text-zinc-500">Delete this analysis and its reports?</span>
                  <Button variant="danger" onClick={() => remove(a.id)}>Delete</Button>
                  <Button variant="ghost" onClick={() => setConfirm(null)}>Cancel</Button>
                </span>
              ) : (
                <span className="flex gap-1">
                  <Link href={`/dashboard/analyses/${a.id}`} className="rounded-lg px-3 py-2 text-sm font-medium text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-500/10">Open</Link>
                  <Button variant="ghost" onClick={() => { setEditing(a.id); setName(a.name); }}>Rename</Button>
                  <Button variant="ghost" onClick={() => setConfirm(a.id)}>Delete</Button>
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
