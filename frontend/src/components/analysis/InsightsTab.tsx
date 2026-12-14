"use client";

import { useCallback, useEffect, useState } from "react";
import { Button, Notice, Section, Skeleton } from "@/components/analysis/shared";
import { type Analysis, type InsightResult, getInsights } from "@/lib/analyses";

const CATEGORY = {
  positive_trend: { label: "Positive trend", icon: "↗", className: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300" },
  negative_trend: { label: "Negative trend", icon: "↘", className: "bg-red-50 text-red-700 dark:bg-red-500/15 dark:text-red-300" },
  unusual: { label: "Unusual observation", icon: "!", className: "bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300" },
  comparison: { label: "Comparison", icon: "⇄", className: "bg-sky-50 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300" },
  opportunity: { label: "Potential opportunity", icon: "★", className: "bg-violet-50 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300" },
  data_quality: { label: "Data-quality warning", icon: "⚠", className: "bg-zinc-100 text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300" },
} as const;

export function InsightsTab({ analysis }: { analysis: Analysis }) {
  const [data, setData] = useState<InsightResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [open, setOpen] = useState<string | null>(null);

  const fetchInsights = useCallback((refresh: boolean) => {
    return getInsights(analysis.id, refresh)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setBusy(false));
  }, [analysis.id]);

  useEffect(() => {
    fetchInsights(false);
  }, [fetchInsights]);

  function regenerate() {
    setBusy(true);
    fetchInsights(true);
  }

  const facts = Object.fromEntries((data?.facts ?? []).map((f) => [f.id, f]));

  return (
    <div>
      <Section
        title="AI Insights"
        description={
          data?.source === "ai"
            ? "Written by AI from verified calculations. Any sentence with a number the data doesn't support is removed."
            : "Generated from verified calculations." + (analysis.ai_enabled ? "" : " (AI writing isn't switched on — add a Gemini key to enable it.)")
        }
        action={<Button variant="secondary" disabled={busy} onClick={regenerate}>{busy ? "Working…" : "Regenerate"}</Button>}
      >
        {error && <Notice kind="error">{error}</Notice>}
        {!data && !error && (
          <div className="space-y-3"><Skeleton className="h-20" /><Skeleton className="h-20" /><Skeleton className="h-20" /></div>
        )}
        {data?.note && <Notice>{data.note}</Notice>}
        {data && (
          <ul className="space-y-3">
            {data.items.map((item, i) => {
              const c = CATEGORY[item.category as keyof typeof CATEGORY] ?? CATEGORY.comparison;
              const key = `${i}`;
              return (
                <li key={key} className={`rounded-2xl border p-4 ${item.important ? "border-brand-500/60" : "border-zinc-200 dark:border-zinc-800"}`}>
                  <div className="flex items-start gap-3">
                    <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-semibold ${c.className}`} aria-hidden="true">{c.icon}</span>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-medium text-zinc-500">
                        {c.label}{item.important && <span className="ml-2 rounded bg-brand-600 px-1.5 py-0.5 text-[10px] text-white">Key finding</span>}
                      </p>
                      <p className="mt-1 font-medium">{item.title}</p>
                      <p className="mt-1 text-sm text-zinc-700 dark:text-zinc-300">{item.text}</p>
                      <button onClick={() => setOpen(open === key ? null : key)} className="mt-2 text-xs text-brand-600 hover:underline">
                        {open === key ? "Hide evidence" : "Show the calculation behind this"}
                      </button>
                      {open === key && (
                        <ul className="mt-2 space-y-1 rounded-lg bg-zinc-50 p-3 text-xs text-zinc-600 dark:bg-zinc-900 dark:text-zinc-400">
                          {item.fact_ids.map((id) => <li key={id}>• {facts[id]?.text ?? id}</li>)}
                        </ul>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Section>
      <p className="text-xs text-zinc-500">
        Correlation is not causation: when two columns move together, it doesn&apos;t prove one causes the other.
        Only summary numbers (not your raw rows) are sent to the AI service.
      </p>
    </div>
  );
}
