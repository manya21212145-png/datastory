"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { PageHeader, useUser } from "@/components/DashboardShell";
import { apiFetch } from "@/lib/api";
import { type AnalysisListItem, listAnalyses } from "@/lib/analyses";
import { getSupabase } from "@/lib/supabase/client";

type Counts = { datasets: number; analyses: number; reports: number; questions: number };
type DatasetRow = { id: string; file_name: string; status: string; created_at: string };

export default function OverviewPage() {
  const user = useUser();
  const [counts, setCounts] = useState<Counts | null>(null);
  const [recent, setRecent] = useState<DatasetRow[]>([]);
  const [apiStatus, setApiStatus] = useState<"checking" | "ok" | "down">("checking");
  const [analyses, setAnalyses] = useState<AnalysisListItem[] | null>(null);

  useEffect(() => {
    const supabase = getSupabase();
    const count = (table: string, filter?: [string, string]) => {
      let q = supabase.from(table).select("*", { count: "exact", head: true });
      if (filter) q = q.eq(filter[0], filter[1]);
      return q.then(({ count }) => count ?? 0);
    };
    // Row Level Security means these only ever count the signed-in user's rows
    Promise.all([
      count("datasets"),
      count("analyses"),
      count("reports"),
      count("usage_events", ["kind", "question"]),
    ]).then(([datasets, analyses, reports, questions]) =>
      setCounts({ datasets, analyses, reports, questions }),
    );
    supabase
      .from("datasets")
      .select("id, file_name, status, created_at")
      .order("created_at", { ascending: false })
      .limit(5)
      .then(({ data }) => setRecent(data ?? []));
    apiFetch("/api/v1/me")
      .then(() => setApiStatus("ok"))
      .catch(() => setApiStatus("down"));
    listAnalyses()
      .then((a) => setAnalyses(a.slice(0, 5)))
      .catch(() => setAnalyses([]));
  }, []);

  const stats: [string, number | undefined][] = [
    ["Datasets", counts?.datasets],
    ["Analyses", counts?.analyses],
    ["Reports", counts?.reports],
    ["Questions asked", counts?.questions],
  ];

  return (
    <div className="fade-in">
      <PageHeader
        title={`Welcome${user ? `, ${user.name}` : ""}`}
        description="Upload a dataset to start a new analysis."
        action={
          <Link href="/dashboard/new" className="rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700">
            Upload dataset
          </Link>
        }
      />

      <section aria-label="Usage" className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map(([label, value]) => (
          <div key={label} className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
            <p className="text-sm text-zinc-500">{label}</p>
            <p className="mt-2 text-2xl font-semibold tabular-nums">{value ?? "–"}</p>
          </div>
        ))}
      </section>

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
          <h2 className="font-semibold">Recent datasets</h2>
          {recent.length === 0 ? (
            <div className="mt-6 rounded-xl border border-dashed border-zinc-300 p-8 text-center dark:border-zinc-700">
              <p className="text-sm text-zinc-500">No datasets yet.</p>
              <Link href="/dashboard/new" className="mt-3 inline-block text-sm font-medium text-brand-600 hover:underline">
                Upload your first file
              </Link>
            </div>
          ) : (
            <ul className="mt-4 divide-y divide-zinc-200 dark:divide-zinc-800">
              {recent.map((d) => (
                <li key={d.id}>
                  <Link href={`/dashboard/datasets/${d.id}`} className="flex items-center justify-between py-3 text-sm hover:text-brand-600">
                    <span className="truncate font-medium">{d.file_name}</span>
                    <span className="text-zinc-500">{new Date(d.created_at).toLocaleDateString("en-IN")}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800">
          <h2 className="font-semibold">Recent analyses</h2>
          {analyses && analyses.length > 0 ? (
            <ul className="mt-4 divide-y divide-zinc-200 dark:divide-zinc-800">
              {analyses.map((a) => (
                <li key={a.id}>
                  <Link href={`/dashboard/analyses/${a.id}`} className="flex items-center justify-between gap-3 py-3 text-sm hover:text-brand-600">
                    <span className="truncate font-medium">{a.name}</span>
                    <span className="shrink-0 text-zinc-500">{new Date(a.updated_at).toLocaleDateString("en-IN")}</span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-6 text-sm text-zinc-500">
              {analyses === null ? "Loading…" : "Your analyses will appear here once you run one."}
            </p>
          )}
          <p className="mt-6 text-xs text-zinc-500">
            Analysis service:{" "}
            <span className={apiStatus === "ok" ? "text-emerald-600" : apiStatus === "down" ? "text-red-600" : ""}>
              {apiStatus === "ok" ? "connected" : apiStatus === "down" ? "not reachable — is the backend running?" : "checking…"}
            </span>
          </p>
        </section>
      </div>
    </div>
  );
}
