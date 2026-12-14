"use client";

import { useEffect, useState } from "react";
import { ChartCard } from "@/components/charts/ChartView";
import { Button, Notice, Section, Select, Skeleton } from "@/components/analysis/shared";
import { type Agg, type Analysis, type ChartResult, type ChartSpec, type ChartType, chartData, saveDashboard } from "@/lib/analyses";

const TYPES: { value: ChartType; label: string; needs: string }[] = [
  { value: "bar", label: "Bar", needs: "Compare categories" },
  { value: "line", label: "Line", needs: "Trends over time" },
  { value: "area", label: "Area", needs: "Trends with volume" },
  { value: "pie", label: "Pie", needs: "Share of a whole" },
  { value: "donut", label: "Donut", needs: "Share of a whole" },
  { value: "histogram", label: "Histogram", needs: "Spread of one number" },
  { value: "scatter", label: "Scatter", needs: "Two numbers together" },
  { value: "box", label: "Box plot", needs: "Typical range per group" },
];
const AGGS: { value: Agg; label: string }[] = [
  { value: "sum", label: "Total" }, { value: "mean", label: "Average" }, { value: "count", label: "Count rows" },
  { value: "median", label: "Median" }, { value: "min", label: "Minimum" }, { value: "max", label: "Maximum" },
];

export function VisualsTab({ analysis, onSaved }: { analysis: Analysis; onSaved: () => void }) {
  const numeric = analysis.columns.filter((c) => c.type === "numeric").map((c) => c.name);
  const all = analysis.columns.map((c) => c.name);
  const first = analysis.recommended[0] ?? { type: "bar" as ChartType, x: all[0], y: numeric[0], agg: "sum" as Agg };
  const [spec, setSpec] = useState<ChartSpec>({ type: first.type, x: first.x, y: first.y, agg: first.agg ?? "sum", sort: "value_desc", limit: 12 });
  const [preview, setPreview] = useState<ChartResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dashboard, setDashboard] = useState<ChartSpec[]>(analysis.dashboard.charts);
  const [saved, setSaved] = useState<{ kind: "success" | "error"; text: string } | null>(null);
  const [dirty, setDirty] = useState(false);

  const needsX = !["histogram"].includes(spec.type);
  const yNumeric = ["histogram", "scatter", "box"].includes(spec.type) || spec.agg !== "count";
  const categories = analysis.columns.filter((c) => c.type === "categorical" || c.type === "boolean").map((c) => c.name);
  const xChoices = spec.type === "scatter" ? numeric : spec.type === "box" ? categories : all;

  useEffect(() => {
    let cancelled = false;
    const t = setTimeout(() => {
      chartData(analysis.id, spec)
        .then((r) => !cancelled && (setPreview(r), setError(null)))
        .catch((e: Error) => !cancelled && (setPreview(null), setError(e.message)));
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [analysis.id, spec]);

  function update(patch: Partial<ChartSpec>) {
    setSpec((s) => ({ ...s, ...patch, title: undefined }));
  }

  function add(s: ChartSpec) {
    setDashboard((d) => [...d, { ...s, title: s.title ?? preview?.title }].slice(0, 12));
    setDirty(true);
  }

  function move(i: number, dir: -1 | 1) {
    setDashboard((d) => {
      const next = [...d];
      const j = i + dir;
      if (j < 0 || j >= next.length) return d;
      [next[i], next[j]] = [next[j], next[i]];
      return next;
    });
    setDirty(true);
  }

  async function save() {
    try {
      await saveDashboard(analysis.id, dashboard, analysis.dashboard.filters ?? {});
      setSaved({ kind: "success", text: "Dashboard saved. It appears on the Overview tab and in your PDF report." });
      setDirty(false);
      onSaved();
    } catch (e) {
      setSaved({ kind: "error", text: e instanceof Error ? e.message : "Couldn't save." });
    }
  }

  return (
    <div>
      <Section title="Build a chart" description="Pick a chart type and columns. Charts are calculated on the server from your data.">
        <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
          <div className="space-y-3 rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
            <Select label="Chart type" value={spec.type} onChange={(e) => {
              const type = e.target.value as ChartType;
              const patch: Partial<ChartSpec> = { type };
              if (type === "scatter") Object.assign(patch, { x: numeric[0], y: numeric[1] ?? numeric[0] });
              else if (spec.type === "scatter") Object.assign(patch, { x: analysis.recommended.find((r) => r.type === "bar")?.x ?? all[0], y: numeric[0] });
              if (["histogram", "box"].includes(type) && !numeric.includes(spec.y ?? "")) patch.y = numeric[0];
              if (type === "box") patch.x = categories.includes(spec.x ?? "") ? spec.x : categories[0];
              update(patch);
            }}>
              {TYPES.map((t) => <option key={t.value} value={t.value}>{t.label} — {t.needs}</option>)}
            </Select>
            {needsX && (
              <Select label={spec.type === "box" ? "Group by (optional)" : "X-axis"} value={spec.x ?? ""} onChange={(e) => update({ x: e.target.value || undefined })}>
                {spec.type === "box" && <option value="">— none —</option>}
                {xChoices.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            )}
            {!["histogram", "scatter", "box"].includes(spec.type) && (
              <Select label="Calculate" value={spec.agg} onChange={(e) => update({ agg: e.target.value as Agg })}>
                {AGGS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}
              </Select>
            )}
            {(yNumeric || spec.type === "scatter") && (
              <Select label="Y-axis (number)" value={spec.y ?? ""} onChange={(e) => update({ y: e.target.value })}>
                {numeric.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            )}
            {["bar", "line", "area"].includes(spec.type) && (
              <>
                <Select label="Sort" value={spec.sort} onChange={(e) => update({ sort: e.target.value as ChartSpec["sort"] })}>
                  <option value="value_desc">Highest first</option>
                  <option value="value_asc">Lowest first</option>
                  <option value="label">By label</option>
                </Select>
                <Select label="Show" value={spec.limit} onChange={(e) => update({ limit: Number(e.target.value) })}>
                  {[5, 10, 12, 20, 50].map((n) => <option key={n} value={n}>Top {n}</option>)}
                </Select>
              </>
            )}
            <Button className="w-full" disabled={!preview} onClick={() => add(spec)}>+ Add to dashboard</Button>
          </div>
          <div>
            {error ? <Notice kind="warning">{error}</Notice> : preview ? <ChartCard result={preview} height={320} /> : <Skeleton className="h-96" />}
          </div>
        </div>
      </Section>

      <Section title="Recommended for your data">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {analysis.recommended.map((r, i) => (
            <div key={i} className="flex flex-col justify-between rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
              <div>
                <p className="font-medium">{r.title}</p>
                <p className="mt-1 text-sm text-zinc-500">{r.why}</p>
              </div>
              <div className="mt-3 flex gap-2">
                <Button variant="secondary" onClick={() => setSpec({ ...r, sort: "value_desc", limit: 12 })}>Open in builder</Button>
                <Button variant="ghost" onClick={() => add(r)}>+ Add</Button>
              </div>
            </div>
          ))}
        </div>
      </Section>

      <Section
        title={`Your dashboard (${dashboard.length})`}
        description="These charts show on the Overview tab and in the PDF report."
        action={<Button disabled={!dirty} onClick={save}>{dirty ? "Save dashboard" : "Saved"}</Button>}
      >
        {saved && <div className="mb-3"><Notice kind={saved.kind}>{saved.text}</Notice></div>}
        {dashboard.length === 0 ? (
          <p className="text-sm text-zinc-500">No charts yet — add one above.</p>
        ) : (
          <ul className="divide-y divide-zinc-200 rounded-2xl border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
            {dashboard.map((c, i) => (
              <li key={i} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
                <span className="truncate"><span className="mr-2 rounded bg-zinc-100 px-1.5 py-0.5 text-xs uppercase text-zinc-500 dark:bg-zinc-800">{c.type}</span>{c.title}</span>
                <span className="flex shrink-0 gap-1">
                  <Button variant="ghost" aria-label="Move up" onClick={() => move(i, -1)} disabled={i === 0}>↑</Button>
                  <Button variant="ghost" aria-label="Move down" onClick={() => move(i, 1)} disabled={i === dashboard.length - 1}>↓</Button>
                  <Button variant="ghost" onClick={() => { setDashboard((d) => d.filter((_, j) => j !== i)); setDirty(true); }}>Remove</Button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
