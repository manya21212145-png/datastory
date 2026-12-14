"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AskTab } from "@/components/analysis/AskTab";
import { CleaningTab } from "@/components/analysis/CleaningTab";
import { ExportTab } from "@/components/analysis/ExportTab";
import { InsightsTab } from "@/components/analysis/InsightsTab";
import { OverviewTab } from "@/components/analysis/OverviewTab";
import { ProfileTab } from "@/components/analysis/ProfileTab";
import { VisualsTab } from "@/components/analysis/VisualsTab";
import { Notice, Skeleton } from "@/components/analysis/shared";
import { type Analysis, getAnalysis, renameAnalysis } from "@/lib/analyses";

const TABS = [
  ["overview", "Overview"],
  ["profile", "Data Profile"],
  ["cleaning", "Data Cleaning"],
  ["visuals", "Visualisations"],
  ["insights", "AI Insights"],
  ["ask", "Ask Your Data"],
  ["export", "Export Report"],
] as const;
export type Tab = (typeof TABS)[number][0];

export function Workspace() {
  const { id } = useParams<{ id: string }>();
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");

  const load = useCallback(() => {
    getAnalysis(id)
      .then((a) => {
        setAnalysis(a);
        setName(a.name);
        setError(null);
      })
      .catch((e: Error) => setError(e.message || "Couldn't open this analysis."));
  }, [id]);

  useEffect(load, [load]);

  async function saveName() {
    const trimmed = name.trim();
    setEditing(false);
    if (!analysis || !trimmed || trimmed === analysis.name) return setName(analysis?.name ?? "");
    try {
      await renameAnalysis(analysis.id, trimmed);
      setAnalysis({ ...analysis, name: trimmed });
    } catch {
      setName(analysis.name);
    }
  }

  if (error && !analysis) {
    return (
      <div className="rounded-2xl border border-zinc-200 p-10 text-center dark:border-zinc-800">
        <p className="text-red-600">{error}</p>
        <div className="mt-4 flex justify-center gap-4 text-sm">
          <button onClick={load} className="font-medium text-brand-600 hover:underline">Try again</button>
          <Link href="/dashboard/history" className="text-zinc-500 hover:underline">Analysis History</Link>
        </div>
      </div>
    );
  }

  if (!analysis) {
    return (
      <div aria-label="Loading">
        <Skeleton className="h-10 w-72" />
        <Skeleton className="mt-6 h-12" />
        <div className="mt-6 grid gap-4 sm:grid-cols-3"><Skeleton className="h-24" /><Skeleton className="h-24" /><Skeleton className="h-24" /></div>
        <p className="mt-4 text-sm text-zinc-500">Analysing your data… the first load after a quiet period can take up to a minute.</p>
      </div>
    );
  }

  const v = analysis.version;
  return (
    <div className="fade-in">
      <Link href={`/dashboard/datasets/${analysis.dataset.id}`} className="text-sm text-zinc-500 hover:text-zinc-900 dark:hover:text-white">
        ← {analysis.dataset.file_name}
      </Link>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        {editing ? (
          <input
            autoFocus
            value={name}
            onChange={(e) => setName(e.target.value)}
            onBlur={saveName}
            onKeyDown={(e) => {
              if (e.key === "Enter") saveName();
              if (e.key === "Escape") {
                setName(analysis.name);
                setEditing(false);
              }
            }}
            aria-label="Analysis name"
            className="min-w-0 flex-1 rounded-lg border border-zinc-300 bg-white px-2 py-1 text-2xl font-semibold dark:border-zinc-700 dark:bg-zinc-950"
          />
        ) : (
          <h1 className="text-2xl font-semibold tracking-tight">
            {analysis.name}
            <button onClick={() => setEditing(true)} className="ml-2 align-middle text-sm font-normal text-zinc-400 hover:text-brand-600" aria-label="Rename analysis">
              ✎ Rename
            </button>
          </h1>
        )}
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${v.version_number > 1 ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300" : "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"}`}>
          {v.version_number > 1 ? `Cleaned copy · v${v.version_number}` : "Original data · v1"}
        </span>
      </div>

      <div role="tablist" aria-label="Analysis sections" className="mt-6 flex gap-1 overflow-x-auto border-b border-zinc-200 dark:border-zinc-800">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            className={`-mb-px whitespace-nowrap border-b-2 px-3.5 py-2.5 text-sm transition-colors ${
              tab === key
                ? "border-brand-600 font-medium text-brand-700 dark:text-brand-100"
                : "border-transparent text-zinc-500 hover:text-zinc-900 dark:hover:text-white"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="pt-6" role="tabpanel">
        {error && <div className="mb-4"><Notice kind="error">{error}</Notice></div>}
        {tab === "overview" && <OverviewTab analysis={analysis} onGo={setTab} />}
        {tab === "profile" && <ProfileTab analysis={analysis} onGo={setTab} />}
        {tab === "cleaning" && <CleaningTab analysis={analysis} onCleaned={load} />}
        {tab === "visuals" && <VisualsTab analysis={analysis} onSaved={load} />}
        {tab === "insights" && <InsightsTab analysis={analysis} />}
        {tab === "ask" && <AskTab analysis={analysis} />}
        {tab === "export" && <ExportTab analysis={analysis} />}
      </div>
    </div>
  );
}
