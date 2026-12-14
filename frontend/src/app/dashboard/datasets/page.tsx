"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/DashboardShell";
import { type Dataset, deleteDataset, listDatasets } from "@/lib/datasets";
import { formatBytes, formatDate, formatNumber } from "@/lib/format";

export default function MyDatasetsPage() {
  const [datasets, setDatasets] = useState<Dataset[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const load = useCallback(() => {
    listDatasets()
      .then((d) => {
        setDatasets(d);
        setError(null);
      })
      .catch((e: Error) => setError(e.message || "Couldn't load your datasets."));
  }, []);

  useEffect(load, [load]);

  async function remove(id: string) {
    setDeletingId(id);
    try {
      await deleteDataset(id);
      setDatasets((d) => d?.filter((x) => x.id !== id) ?? null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't delete this dataset.");
    } finally {
      setDeletingId(null);
      setConfirmId(null);
    }
  }

  return (
    <div className="fade-in">
      <PageHeader
        title="My Datasets"
        description="Files you've uploaded. Only you can see them."
        action={
          <Link href="/dashboard/new" className="rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700">
            Upload dataset
          </Link>
        }
      />

      {error && (
        <div role="alert" className="mb-6 flex items-center justify-between gap-4 rounded-lg bg-red-50 p-3 text-sm text-red-700 dark:bg-red-500/10 dark:text-red-300">
          <span>{error}</span>
          <button onClick={load} className="font-medium underline">Try again</button>
        </div>
      )}

      {datasets === null && !error && (
        <div className="space-y-3" aria-label="Loading">
          {[0, 1, 2].map((i) => (
            <div key={i} className="h-16 animate-pulse rounded-xl bg-zinc-100 dark:bg-zinc-900" />
          ))}
          <p className="text-sm text-zinc-500">Loading… the first load after a quiet period can take up to a minute.</p>
        </div>
      )}

      {datasets?.length === 0 && (
        <div className="rounded-2xl border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <p className="text-zinc-500">You haven&apos;t uploaded any datasets yet.</p>
          <Link href="/dashboard/new" className="mt-3 inline-block text-sm font-medium text-brand-600 hover:underline">
            Upload your first file
          </Link>
        </div>
      )}

      {datasets && datasets.length > 0 && (
        <div className="overflow-x-auto rounded-2xl border border-zinc-200 dark:border-zinc-800">
          <table className="w-full text-left text-sm">
            <thead className="bg-zinc-50 text-zinc-500 dark:bg-zinc-900">
              <tr>
                <th className="px-4 py-3 font-medium">File</th>
                <th className="px-4 py-3 font-medium">Rows</th>
                <th className="px-4 py-3 font-medium">Columns</th>
                <th className="px-4 py-3 font-medium">Size</th>
                <th className="px-4 py-3 font-medium">Uploaded</th>
                <th className="px-4 py-3"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
              {datasets.map((d) => (
                <tr key={d.id} className="hover:bg-zinc-50 dark:hover:bg-zinc-900/60">
                  <td className="px-4 py-3">
                    <Link href={`/dashboard/datasets/${d.id}`} className="font-medium hover:text-brand-600">
                      {d.file_name}
                    </Link>
                    <span className="ml-2 rounded bg-zinc-100 px-1.5 py-0.5 text-xs uppercase text-zinc-500 dark:bg-zinc-800">
                      {d.file_type}
                    </span>
                  </td>
                  <td className="px-4 py-3 tabular-nums">{formatNumber(d.row_count)}</td>
                  <td className="px-4 py-3 tabular-nums">{formatNumber(d.column_count)}</td>
                  <td className="px-4 py-3 tabular-nums">{formatBytes(d.size_bytes)}</td>
                  <td className="px-4 py-3">{formatDate(d.created_at)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    {confirmId === d.id ? (
                      <span className="inline-flex items-center gap-2">
                        <span className="text-zinc-500">Delete permanently?</span>
                        <button
                          onClick={() => remove(d.id)}
                          disabled={deletingId === d.id}
                          className="rounded-md bg-red-600 px-2.5 py-1 text-white hover:bg-red-700 disabled:opacity-60"
                        >
                          {deletingId === d.id ? "Deleting…" : "Delete"}
                        </button>
                        <button onClick={() => setConfirmId(null)} className="rounded-md px-2.5 py-1 hover:bg-zinc-100 dark:hover:bg-zinc-800">
                          Cancel
                        </button>
                      </span>
                    ) : (
                      <span className="inline-flex gap-1">
                        <Link href={`/dashboard/datasets/${d.id}`} className="rounded-md px-2.5 py-1 text-brand-600 hover:bg-brand-50 dark:hover:bg-brand-500/10">
                          Open
                        </Link>
                        <button
                          onClick={() => setConfirmId(d.id)}
                          aria-label={`Delete ${d.file_name}`}
                          className="rounded-md px-2.5 py-1 text-zinc-500 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10"
                        >
                          Delete
                        </button>
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
