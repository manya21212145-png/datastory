"use client";

import Link from "next/link";
import { useState } from "react";
import { Button, Notice, Section } from "@/components/analysis/shared";
import { type Analysis, downloadCleanedCsv, downloadReport } from "@/lib/analyses";

export function ExportTab({ analysis }: { analysis: Analysis }) {
  const [title, setTitle] = useState(analysis.name);
  const [busy, setBusy] = useState<"pdf" | "csv" | null>(null);
  const [message, setMessage] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  async function run(kind: "pdf" | "csv") {
    setBusy(kind);
    setMessage(null);
    try {
      if (kind === "pdf") {
        await downloadReport(analysis.id, title.trim() || analysis.name);
        setMessage({ kind: "success", text: "Report downloaded. A copy is saved in Saved Reports." });
      } else {
        await downloadCleanedCsv(analysis.dataset.id, analysis.version.id);
        setMessage({ kind: "success", text: "CSV downloaded." });
      }
    } catch (e) {
      setMessage({ kind: "error", text: e instanceof Error ? e.message : "Download failed." });
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="max-w-3xl">
      {message && (
        <div className="mb-4">
          <Notice kind={message.kind}>
            {message.text}{" "}
            {message.kind === "success" && busy === null && message.text.includes("Saved Reports") && (
              <Link href="/dashboard/reports" className="font-medium underline">Open Saved Reports</Link>
            )}
          </Notice>
        </div>
      )}

      <Section title="PDF report" description="A professional report for class, a client or your manager.">
        <div className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
          <label className="block text-sm">
            <span className="mb-1 block text-xs font-medium text-zinc-500">Report title</span>
            <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120}
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950" />
          </label>
          <p className="mt-3 text-sm text-zinc-500">
            Includes: dataset information, analysis summary, important statistics, your dashboard charts, AI insights,
            data-quality findings and final observations.
          </p>
          <Button className="mt-4" disabled={busy !== null} onClick={() => run("pdf")}>
            {busy === "pdf" ? "Building report… (up to a minute)" : "Download PDF report"}
          </Button>
        </div>
      </Section>

      <Section title="Cleaned data (CSV)" description={analysis.version.version_number > 1
        ? `Downloads cleaned copy v${analysis.version.version_number} with ${analysis.version.transformation_log.length} cleaning step(s) applied.`
        : "No cleaning has been applied yet, so this downloads your data as uploaded."}>
        <div className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
          <p className="text-sm text-zinc-500">
            Opens in Excel or Google Sheets. Cells that look like formulas are made safe so they can&apos;t run.
          </p>
          <Button variant="secondary" className="mt-4" disabled={busy !== null} onClick={() => run("csv")}>
            {busy === "csv" ? "Preparing…" : "Download CSV"}
          </Button>
        </div>
      </Section>
    </div>
  );
}
