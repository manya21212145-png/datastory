"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { createAnalysis } from "@/lib/analyses";
import { type Preview, getPreview } from "@/lib/datasets";
import { TYPE_LABELS, formatBytes, formatDate, formatNumber } from "@/lib/format";

const PAGE_SIZES = [25, 50, 100];

function Cell({ value }: { value: string | number | boolean | null }) {
  if (value === null || value === "") {
    return <span className="text-xs italic text-red-500/80">empty</span>;
  }
  return <>{String(value)}</>;
}

export function DatasetPreview() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<Preview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [reloadKey, setReloadKey] = useState(0);
  const router = useRouter();
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  async function startAnalysis() {
    setStarting(true);
    setStartError(null);
    try {
      const a = await createAnalysis(id);
      router.push(`/dashboard/analyses/${a.id}`);
    } catch (e) {
      setStartError(e instanceof Error ? e.message : "Couldn't start the analysis.");
      setStarting(false);
    }
  }

  // Wait until the user stops typing before searching
  useEffect(() => {
    const t = setTimeout(() => {
      const next = searchInput.trim();
      if (next === search) return;
      setLoading(true);
      setSearch(next);
      setPage(1);
    }, 350);
    return () => clearTimeout(t);
  }, [searchInput, search]);

  useEffect(() => {
    let cancelled = false;
    getPreview(id, page, pageSize, search)
      .then((d) => {
        if (cancelled) return;
        setData(d);
        setError(null);
      })
      .catch((e: Error) => !cancelled && setError(e.message || "Couldn't load this dataset."))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [id, page, pageSize, search, reloadKey]);

  function go(update: () => void) {
    setLoading(true);
    update();
  }

  if (error && !data) {
    return (
      <div className="rounded-2xl border border-zinc-200 p-10 text-center dark:border-zinc-800">
        <p className="text-red-600">{error}</p>
        <div className="mt-4 flex justify-center gap-3 text-sm">
          <button onClick={() => go(() => setReloadKey((k) => k + 1))} className="font-medium text-brand-600 hover:underline">
            Try again
          </button>
          <Link href="/dashboard/datasets" className="text-zinc-500 hover:underline">Back to My Datasets</Link>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div aria-label="Loading">
        <div className="h-8 w-64 animate-pulse rounded bg-zinc-100 dark:bg-zinc-900" />
        <div className="mt-6 h-96 animate-pulse rounded-2xl bg-zinc-100 dark:bg-zinc-900" />
        <p className="mt-3 text-sm text-zinc-500">Reading your file… this can take up to a minute the first time.</p>
      </div>
    );
  }

  const d = data.dataset;
  const missingTypes = data.columns.filter((c) => c.type === "mixed" || c.type === "empty");
  const firstRow = data.total_rows === 0 ? 0 : (data.page - 1) * data.page_size + 1;
  const lastRow = Math.min(data.page * data.page_size, data.total_rows);

  return (
    <div className="fade-in">
      <Link href="/dashboard/datasets" className="text-sm text-zinc-500 hover:text-zinc-900 dark:hover:text-white">
        ← My Datasets
      </Link>

      <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-semibold tracking-tight">{d.file_name}</h1>
          <p className="mt-1 text-sm text-zinc-500">Uploaded {formatDate(d.created_at)} · {formatBytes(d.size_bytes)}</p>
        </div>
        <button
          onClick={startAnalysis}
          disabled={starting}
          className="rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-60"
        >
          {starting ? "Starting analysis…" : "Continue to analysis →"}
        </button>
      </div>
      {startError && (
        <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700 dark:bg-red-500/10 dark:text-red-300">{startError}</p>
      )}

      <section aria-label="Dataset summary" className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          ["Rows", formatNumber(d.row_count)],
          ["Columns", formatNumber(d.column_count)],
          ["Number columns", String(data.columns.filter((c) => c.type === "numeric").length)],
          ["Date columns", String(data.columns.filter((c) => c.type === "datetime").length)],
        ].map(([label, value]) => (
          <div key={label} className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
            <p className="text-sm text-zinc-500">{label}</p>
            <p className="mt-1 text-xl font-semibold tabular-nums">{value}</p>
          </div>
        ))}
      </section>

      {missingTypes.length > 0 && (
        <p className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-800 dark:bg-amber-500/10 dark:text-amber-300">
          Heads up: {missingTypes.map((c) => `“${c.name}”`).join(", ")}{" "}
          {missingTypes.length === 1 ? "has" : "have"} mixed or empty values. You can fix this in the Data Cleaning step after you continue.
        </p>
      )}

      <section className="mt-6">
        <h2 className="mb-3 font-semibold">Columns</h2>
        <ul className="flex flex-wrap gap-2">
          {data.columns.map((c) => {
            const t = TYPE_LABELS[c.type] ?? TYPE_LABELS.categorical;
            return (
              <li key={c.name} className="flex items-center gap-2 rounded-lg border border-zinc-200 px-2.5 py-1.5 text-sm dark:border-zinc-800">
                <span className="font-medium">{c.name}</span>
                <span className={`rounded px-1.5 py-0.5 text-xs ${t.className}`}>{t.label}</span>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="mt-8">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold">Data preview</h2>
          <div className="flex items-center gap-2">
            <label className="sr-only" htmlFor="search">Search in this dataset</label>
            <input
              id="search"
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search in data…"
              className="w-56 rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/30 dark:border-zinc-700 dark:bg-zinc-950"
            />
            <label className="sr-only" htmlFor="page-size">Rows per page</label>
            <select
              id="page-size"
              value={pageSize}
              onChange={(e) => go(() => {
                setPageSize(Number(e.target.value));
                setPage(1);
              })}
              className="rounded-lg border border-zinc-300 bg-white px-2 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-950"
            >
              {PAGE_SIZES.map((s) => (
                <option key={s} value={s}>{s} rows</option>
              ))}
            </select>
          </div>
        </div>

        <div className={`overflow-auto rounded-2xl border border-zinc-200 dark:border-zinc-800 ${loading ? "opacity-60" : ""}`} style={{ maxHeight: "60vh" }}>
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-zinc-50 dark:bg-zinc-900">
              <tr>
                <th className="px-3 py-2 text-xs font-medium text-zinc-400">#</th>
                {data.columns.map((c) => (
                  <th key={c.name} className={`whitespace-nowrap px-3 py-2 font-medium ${c.type === "numeric" ? "text-right" : ""}`}>{c.name}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/70">
              {data.rows.map((row, i) => (
                <tr key={data.row_numbers[i]} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/60">
                  <td className="px-3 py-2 text-xs tabular-nums text-zinc-400">{data.row_numbers[i]}</td>
                  {row.map((value, j) => (
                    <td
                      key={j}
                      className={`max-w-xs truncate whitespace-nowrap px-3 py-2 ${data.columns[j]?.type === "numeric" ? "text-right tabular-nums" : ""}`}
                    >
                      <Cell value={value} />
                    </td>
                  ))}
                </tr>
              ))}
              {data.rows.length === 0 && (
                <tr>
                  <td colSpan={data.columns.length + 1} className="px-3 py-10 text-center text-zinc-500">
                    {data.search ? `No rows contain “${data.search}”.` : "This file has no rows."}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-sm text-zinc-500">
          <p aria-live="polite">
            Showing {formatNumber(firstRow)}–{formatNumber(lastRow)} of {formatNumber(data.total_rows)} rows
            {data.search && ` matching “${data.search}”`}
          </p>
          <div className="flex items-center gap-2">
            <button
              onClick={() => go(() => setPage((p) => Math.max(1, p - 1)))}
              disabled={data.page <= 1 || loading}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 hover:bg-zinc-50 disabled:opacity-40 dark:border-zinc-700 dark:hover:bg-zinc-900"
            >
              Previous
            </button>
            <span className="tabular-nums">Page {data.page} of {data.total_pages}</span>
            <button
              onClick={() => go(() => setPage((p) => Math.min(data.total_pages, p + 1)))}
              disabled={data.page >= data.total_pages || loading}
              className="rounded-lg border border-zinc-300 px-3 py-1.5 hover:bg-zinc-50 disabled:opacity-40 dark:border-zinc-700 dark:hover:bg-zinc-900"
            >
              Next
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
