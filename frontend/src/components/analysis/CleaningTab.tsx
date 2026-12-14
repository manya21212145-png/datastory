"use client";

import { useEffect, useState } from "react";
import { Button, Notice, Section, Select, Skeleton, fmtNum } from "@/components/analysis/shared";
import {
  type Analysis, type CleaningOp, type Suggestion, applyCleaning, getProfile, previewCleaning,
} from "@/lib/analyses";

const SEVERITY = {
  high: "bg-red-50 text-red-700 dark:bg-red-500/15 dark:text-red-300",
  medium: "bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300",
  low: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
};

type Preview = Awaited<ReturnType<typeof previewCleaning>>;

function describe(op: CleaningOp): string {
  switch (op.op) {
    case "remove_duplicates": return "Remove duplicate rows";
    case "fill_missing": return op.strategy === "value" ? `Fill empty “${op.column}” with “${op.value}”` : `Fill empty “${op.column}” with the ${op.strategy === "zero" ? "number 0" : op.strategy}`;
    case "drop_missing": return `Remove rows where “${op.column}” is empty`;
    case "trim_whitespace": return `Trim extra spaces in “${op.column}”`;
    case "standardize_case": return `Make “${op.column}” capitalisation consistent`;
    case "convert_numeric": return `Convert “${op.column}” to numbers`;
    default: return op.op;
  }
}

export function CleaningTab({ analysis, onCleaned }: { analysis: Analysis; onCleaned: () => void }) {
  const [suggestions, setSuggestions] = useState<Suggestion[] | null>(null);
  const [chosen, setChosen] = useState<Record<string, CleaningOp>>({});
  const [preview, setPreview] = useState<Preview | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "error" | "success"; text: string } | null>(null);
  const [custom, setCustom] = useState<CleaningOp>({ op: "drop_missing", column: analysis.columns[0]?.name });

  useEffect(() => {
    getProfile(analysis.dataset.id)
      .then((r) => setSuggestions(r.suggestions))
      .catch((e: Error) => setMessage({ kind: "error", text: e.message }));
  }, [analysis.dataset.id, analysis.version.id]);

  const ops = Object.values(chosen);

  function toggle(s: Suggestion, op: CleaningOp | null) {
    setPreview(null);
    setChosen((c) => {
      const next = { ...c };
      if (op) next[s.id] = op;
      else delete next[s.id];
      return next;
    });
  }

  async function runPreview() {
    setBusy(true);
    setMessage(null);
    try {
      setPreview(await previewCleaning(analysis.dataset.id, ops));
    } catch (e) {
      setMessage({ kind: "error", text: e instanceof Error ? e.message : "Preview failed." });
    } finally {
      setBusy(false);
    }
  }

  async function apply() {
    setBusy(true);
    try {
      const r = await applyCleaning(analysis.dataset.id, ops, analysis.id);
      setMessage({ kind: "success", text: `Saved as a cleaned copy (version ${r.version.version_number}). Your original file is unchanged.` });
      setChosen({});
      setPreview(null);
      onCleaned();
    } catch (e) {
      setMessage({ kind: "error", text: e instanceof Error ? e.message : "Cleaning failed." });
    } finally {
      setBusy(false);
    }
  }

  const log = analysis.version.transformation_log;
  return (
    <div>
      {message && <div className="mb-4"><Notice kind={message.kind}>{message.text}</Notice></div>}

      {log.length > 0 && (
        <Section title="Already applied" description={`This analysis uses cleaned copy v${analysis.version.version_number}.`}>
          <ol className="list-decimal space-y-1 pl-5 text-sm">
            {log.map((step, i) => <li key={i}>{step.description}</li>)}
          </ol>
        </Section>
      )}

      <Section title="Suggested fixes" description="Choose what to fix, preview the result, then approve. Nothing changes until you approve.">
        {!suggestions ? (
          <Skeleton className="h-40" />
        ) : suggestions.length === 0 ? (
          <Notice kind="success">No common problems found — no duplicates, empty values or formatting issues.</Notice>
        ) : (
          <ul className="space-y-3">
            {suggestions.map((s) => {
              const picked = chosen[s.id];
              const options = [s.operation, ...(s.alternatives ?? [])];
              return (
                <li key={s.id} className={`rounded-2xl border p-4 ${picked ? "border-brand-500 bg-brand-50/50 dark:bg-brand-500/5" : "border-zinc-200 dark:border-zinc-800"}`}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="font-medium">
                        {s.issue}
                        <span className={`ml-2 rounded px-1.5 py-0.5 text-xs ${SEVERITY[s.severity]}`}>{s.severity}</span>
                      </p>
                      <p className="mt-1 text-sm text-zinc-500">{s.explanation}</p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {options.map((op) => {
                        const on = picked && JSON.stringify(picked) === JSON.stringify(op);
                        return (
                          <Button key={JSON.stringify(op)} variant={on ? "primary" : "secondary"} onClick={() => toggle(s, on ? null : op)}>
                            {on ? "✓ " : ""}{describe(op)}
                          </Button>
                        );
                      })}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section title="Add your own step">
        <div className="flex flex-wrap items-end gap-3 rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
          <div className="w-60">
            <Select label="Action" value={custom.op} onChange={(e) => setCustom({ ...custom, op: e.target.value, strategy: e.target.value === "fill_missing" ? "median" : undefined })}>
              <option value="drop_missing">Remove rows where a column is empty</option>
              <option value="fill_missing">Fill empty values</option>
              <option value="trim_whitespace">Trim extra spaces</option>
              <option value="standardize_case">Make capitalisation consistent</option>
              <option value="convert_numeric">Convert to numbers</option>
            </Select>
          </div>
          <div className="w-44">
            <Select label="Column" value={custom.column} onChange={(e) => setCustom({ ...custom, column: e.target.value })}>
              {analysis.columns.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
            </Select>
          </div>
          {custom.op === "fill_missing" && (
            <div className="w-40">
              <Select label="Fill with" value={custom.strategy} onChange={(e) => setCustom({ ...custom, strategy: e.target.value, value: e.target.value === "value" ? "Unknown" : undefined })}>
                <option value="median">Median (numbers)</option>
                <option value="mean">Average (numbers)</option>
                <option value="zero">0 (numbers)</option>
                <option value="value">“Unknown” (text)</option>
              </Select>
            </div>
          )}
          <Button variant="secondary" onClick={() => { setPreview(null); setChosen((c) => ({ ...c, [`custom:${Date.now()}`]: custom })); }}>
            Add step
          </Button>
        </div>
      </Section>

      <div className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-zinc-500">
            {ops.length ? `${ops.length} step(s) selected: ${ops.map(describe).join(" → ")}` : "No steps selected."}
          </p>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={!ops.length || busy} onClick={runPreview}>Preview changes</Button>
            <Button disabled={!preview || busy} onClick={apply} title={!preview ? "Preview first" : undefined}>
              {busy ? "Working…" : "Approve and apply"}
            </Button>
          </div>
        </div>
        {preview && (
          <div className="mt-4 rounded-xl border border-zinc-200 p-4 dark:border-zinc-800">
            <p className="text-sm font-medium">Before → after</p>
            <div className="mt-2 grid grid-cols-3 gap-3 text-sm">
              <p>Rows: <b className="tabular-nums">{fmtNum(preview.summary.rows_before)} → {fmtNum(preview.summary.rows_after)}</b></p>
              <p>Empty values: <b className="tabular-nums">{fmtNum(preview.summary.missing_before)} → {fmtNum(preview.summary.missing_after)}</b></p>
              <p>Duplicates: <b className="tabular-nums">{fmtNum(preview.summary.duplicates_before)} → {fmtNum(preview.summary.duplicates_after)}</b></p>
            </div>
            <div className="mt-3 max-h-56 overflow-auto rounded-lg border border-zinc-100 dark:border-zinc-800">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-zinc-50 dark:bg-zinc-900"><tr>{preview.columns.map((c) => <th key={c} className="px-2 py-1.5 font-medium">{c}</th>)}</tr></thead>
                <tbody>
                  {preview.sample.map((row, i) => (
                    <tr key={i} className="border-t border-zinc-100 dark:border-zinc-800">
                      {(row as unknown[]).map((v, j) => <td key={j} className="whitespace-nowrap px-2 py-1">{v == null ? <span className="italic text-red-500">empty</span> : String(v)}</td>)}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-xs text-zinc-500">First 10 rows after cleaning. Approving saves a new copy; the original stays as it is.</p>
          </div>
        )}
      </div>
    </div>
  );
}
