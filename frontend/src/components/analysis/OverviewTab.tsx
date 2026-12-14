"use client";

import { useEffect, useMemo, useState } from "react";
import { ChartCard } from "@/components/charts/ChartView";
import type { Tab } from "@/components/analysis/Workspace";
import { Button, Notice, Section, Select, Skeleton, fmtNum } from "@/components/analysis/shared";
import { type Analysis, type ChartResult, type Filters, type Kpi, dashboardData, saveDashboard } from "@/lib/analyses";

export function FilterBar({ analysis, filters, onChange }: {
  analysis: Analysis; filters: Filters; onChange: (f: Filters) => void;
}) {
  const cats = Object.entries(analysis.filter_options.categories).slice(0, 3);
  const dates = Object.entries(analysis.filter_options.dates);
  const dateCol = filters.date_column ?? dates[0]?.[0];
  if (!cats.length && !dates.length) return null;
  const active = Object.values(filters.categories ?? {}).some((v) => v.length) || filters.date_from || filters.date_to;

  return (
    <div className="mb-6 flex flex-wrap items-end gap-3 rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
      {cats.map(([col, values]) => (
        <div key={col} className="w-40">
          <Select
            label={col}
            value={filters.categories?.[col]?.[0] ?? ""}
            onChange={(e) => {
              const categories = { ...(filters.categories ?? {}) };
              if (e.target.value) categories[col] = [e.target.value];
              else delete categories[col];
              onChange({ ...filters, categories });
            }}
          >
            <option value="">All</option>
            {values.map((v) => <option key={v} value={v}>{v}</option>)}
          </Select>
        </div>
      ))}
      {dateCol && (
        <>
          <label className="text-sm">
            <span className="mb-1 block text-xs font-medium text-zinc-500">{dateCol} from</span>
            <input
              type="date"
              value={filters.date_from ?? ""}
              min={analysis.filter_options.dates[dateCol].min}
              max={analysis.filter_options.dates[dateCol].max}
              onChange={(e) => onChange({ ...filters, date_column: dateCol, date_from: e.target.value || undefined })}
              className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            />
          </label>
          <label className="text-sm">
            <span className="mb-1 block text-xs font-medium text-zinc-500">to</span>
            <input
              type="date"
              value={filters.date_to ?? ""}
              min={analysis.filter_options.dates[dateCol].min}
              max={analysis.filter_options.dates[dateCol].max}
              onChange={(e) => onChange({ ...filters, date_column: dateCol, date_to: e.target.value || undefined })}
              className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            />
          </label>
        </>
      )}
      {active && <Button variant="ghost" onClick={() => onChange({})}>Clear filters</Button>}
    </div>
  );
}

export function KpiCards({ kpis }: { kpis: Kpi[] }) {
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-6">
      {kpis.map((k) => (
        <div key={k.label} className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
          <p className="truncate text-xs text-zinc-500" title={k.label}>{k.label}</p>
          <p className="mt-1.5 truncate text-xl font-semibold tabular-nums" title={String(k.value)}>
            {k.format === "text" ? k.value : fmtNum(k.value as number)}
          </p>
          {k.detail != null && <p className="text-xs text-zinc-500 tabular-nums">{fmtNum(k.detail)}</p>}
        </div>
      ))}
    </div>
  );
}

export function OverviewTab({ analysis, onGo }: { analysis: Analysis; onGo: (t: Tab) => void }) {
  const [filters, setFilters] = useState<Filters>(analysis.dashboard.filters ?? {});
  const [data, setData] = useState<{ kpis: Kpi[]; charts: ChartResult[]; rows: number; total_rows: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const charts = analysis.dashboard.charts;
  const filterKey = useMemo(() => JSON.stringify(filters), [filters]);

  useEffect(() => {
    let cancelled = false;
    dashboardData(analysis.id, charts, JSON.parse(filterKey))
      .then((d) => !cancelled && (setData(d), setError(null)))
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [analysis.id, charts, filterKey]);

  async function saveView() {
    try {
      await saveDashboard(analysis.id, charts, filters);
      setSaved("Dashboard and filters saved.");
    } catch (e) {
      setSaved(e instanceof Error ? e.message : "Couldn't save.");
    }
    setTimeout(() => setSaved(null), 3000);
  }

  const p = analysis.profile;
  return (
    <div>
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        {[
          ["Dataset", analysis.dataset.file_name, `${fmtNum(p.row_count)} rows × ${p.column_count} columns`],
          ["Data quality", p.duplicate_rows || p.total_missing ? "Needs attention" : "Looks clean",
            `${p.duplicate_rows} duplicate rows · ${p.total_missing} empty values`],
          ["Version", analysis.version.version_number > 1 ? `Cleaned copy (v${analysis.version.version_number})` : "Original upload",
            analysis.version.transformation_log.length ? `${analysis.version.transformation_log.length} cleaning step(s)` : "No changes made"],
        ].map(([label, value, detail]) => (
          <div key={label} className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
            <p className="text-xs text-zinc-500">{label}</p>
            <p className="mt-1 truncate font-semibold">{value}</p>
            <p className="text-xs text-zinc-500">{detail}</p>
          </div>
        ))}
      </div>

      {(p.duplicate_rows > 0 || p.total_missing > 0) && (
        <div className="mb-6">
          <Notice kind="warning">
            Your data has {p.duplicate_rows} duplicate row(s) and {p.total_missing} empty value(s).{" "}
            <button onClick={() => onGo("cleaning")} className="font-medium underline">Review cleaning suggestions</button>
          </Notice>
        </div>
      )}

      <FilterBar analysis={analysis} filters={filters} onChange={setFilters} />

      {error && <div className="mb-4"><Notice kind="error">{error}</Notice></div>}

      <Section
        title="Key numbers"
        description={data && data.rows !== data.total_rows ? `Filtered: ${fmtNum(data.rows)} of ${fmtNum(data.total_rows)} rows` : undefined}
        action={
          <div className="flex items-center gap-2">
            {saved && <span className="text-sm text-emerald-600">{saved}</span>}
            <Button variant="secondary" onClick={saveView}>Save dashboard</Button>
            <Button variant="secondary" onClick={() => onGo("visuals")}>Customise charts</Button>
          </div>
        }
      >
        {data ? <KpiCards kpis={data.kpis} /> : <Skeleton className="h-24" />}
      </Section>

      <Section title="Charts">
        <div className="grid gap-4 lg:grid-cols-2">
          {data
            ? data.charts.map((c, i) => <ChartCard key={i} result={c} />)
            : charts.map((_, i) => <Skeleton key={i} className="h-80" />)}
        </div>
        {charts.length === 0 && <p className="text-sm text-zinc-500">No charts yet. Add some in Visualisations.</p>}
      </Section>

      <div className="grid gap-4 sm:grid-cols-2">
        <button onClick={() => onGo("insights")} className="rounded-2xl border border-zinc-200 p-5 text-left hover:border-brand-500 dark:border-zinc-800">
          <p className="font-semibold">AI Insights →</p>
          <p className="mt-1 text-sm text-zinc-500">Plain-language findings, each backed by a calculation.</p>
        </button>
        <button onClick={() => onGo("ask")} className="rounded-2xl border border-zinc-200 p-5 text-left hover:border-brand-500 dark:border-zinc-800">
          <p className="font-semibold">Ask Your Data →</p>
          <p className="mt-1 text-sm text-zinc-500">e.g. “Which month had the lowest revenue?”</p>
        </button>
      </div>
    </div>
  );
}
