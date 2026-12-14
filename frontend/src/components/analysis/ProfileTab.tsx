"use client";

import type { Tab } from "@/components/analysis/Workspace";
import { Notice, Section, fmtNum } from "@/components/analysis/shared";
import type { Analysis } from "@/lib/analyses";
import { TYPE_LABELS } from "@/lib/format";

export function ProfileTab({ analysis, onGo }: { analysis: Analysis; onGo: (t: Tab) => void }) {
  const p = analysis.profile;
  const types = p.column_types;
  const counts = Object.values(types).reduce<Record<string, number>>((acc, t) => ({ ...acc, [t]: (acc[t] ?? 0) + 1 }), {});

  return (
    <div>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          ["Rows", fmtNum(p.row_count)],
          ["Columns", fmtNum(p.column_count)],
          ["Duplicate rows", fmtNum(p.duplicate_rows)],
          ["Empty values", fmtNum(p.total_missing)],
          ["Number columns", counts.numeric ?? 0],
          ["Text columns", (counts.categorical ?? 0) + (counts.boolean ?? 0)],
          ["Date columns", counts.datetime ?? 0],
          ["Mixed / empty columns", (counts.mixed ?? 0) + (counts.empty ?? 0)],
        ].map(([label, value]) => (
          <div key={String(label)} className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
            <p className="text-xs text-zinc-500">{label}</p>
            <p className="mt-1 text-xl font-semibold tabular-nums">{value}</p>
          </div>
        ))}
      </div>

      {(p.warnings.length > 0 || p.duplicate_rows > 0 || p.total_missing > 0) && (
        <div className="mt-6 space-y-2">
          {p.warnings.map((w) => <Notice key={w} kind="warning">{w}</Notice>)}
          <Notice kind="info">
            Found issues?{" "}
            <button onClick={() => onGo("cleaning")} className="font-medium text-brand-600 underline">Go to Data Cleaning</button>{" "}
            to fix them on a copy — your original file is never changed.
          </Notice>
        </div>
      )}

      <Section title="Column details" description="Every number here is calculated directly from your data.">
        <div className="overflow-x-auto rounded-2xl border border-zinc-200 dark:border-zinc-800">
          <table className="w-full text-left text-sm">
            <thead className="bg-zinc-50 text-xs text-zinc-500 dark:bg-zinc-900">
              <tr>
                {["Column", "Type", "Empty", "Unique", "Min", "Max", "Average", "Median", "Std dev", "Outliers", "Most common"].map((h) => (
                  <th key={h} className="whitespace-nowrap px-3 py-2.5 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
              {Object.entries(types).map(([col, type]) => {
                const n = p.numeric_summary[col];
                const c = p.categorical_summary[col];
                const t = TYPE_LABELS[type] ?? TYPE_LABELS.categorical;
                const missing = p.missing_values[col] ?? 0;
                return (
                  <tr key={col}>
                    <td className="whitespace-nowrap px-3 py-2.5 font-medium">{col}</td>
                    <td className="px-3 py-2.5"><span className={`rounded px-1.5 py-0.5 text-xs ${t.className}`}>{t.label}</span></td>
                    <td className={`px-3 py-2.5 tabular-nums ${missing ? "font-medium text-red-600" : ""}`}>{fmtNum(missing)}</td>
                    <td className="px-3 py-2.5 tabular-nums">{fmtNum(p.unique_values[col])}</td>
                    <td className="px-3 py-2.5 tabular-nums">{n ? fmtNum(n.min) : "–"}</td>
                    <td className="px-3 py-2.5 tabular-nums">{n ? fmtNum(n.max) : "–"}</td>
                    <td className="px-3 py-2.5 tabular-nums">{n ? fmtNum(n.mean) : "–"}</td>
                    <td className="px-3 py-2.5 tabular-nums">{n ? fmtNum(n.median) : "–"}</td>
                    <td className="px-3 py-2.5 tabular-nums">{n ? fmtNum(n.std) : "–"}</td>
                    <td className={`px-3 py-2.5 tabular-nums ${n?.outliers ? "font-medium text-amber-600" : ""}`}>{n ? fmtNum(n.outliers ?? 0) : "–"}</td>
                    <td className="max-w-[12rem] truncate px-3 py-2.5" title={c?.most_common ?? ""}>{c?.most_common ?? "–"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-zinc-500">
          Outliers use the 1.5 × IQR rule. Std dev is the sample standard deviation. Duplicate rows count the extra copies.
        </p>
      </Section>

      {Object.keys(p.categorical_summary).length > 0 && (
        <Section title="Most frequent values">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {Object.entries(p.categorical_summary).map(([col, c]) => {
              const max = Math.max(...c.top_values.map((v) => v.count), 1);
              return (
                <div key={col} className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
                  <p className="mb-3 font-medium">{col} <span className="text-xs font-normal text-zinc-500">· {c.unique} unique</span></p>
                  <ul className="space-y-1.5">
                    {c.top_values.slice(0, 6).map((v) => (
                      <li key={v.value} className="text-sm">
                        <div className="flex justify-between gap-2"><span className="truncate">{v.value}</span><span className="tabular-nums text-zinc-500">{fmtNum(v.count)}</span></div>
                        <div className="mt-0.5 h-1.5 rounded-full bg-zinc-100 dark:bg-zinc-800">
                          <div className="h-full rounded-full bg-brand-500" style={{ width: `${(v.count / max) * 100}%` }} />
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </Section>
      )}
    </div>
  );
}
