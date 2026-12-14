"use client";

import { useEffect, useState } from "react";
import { PageHeader, useUser } from "@/components/DashboardShell";
import { ThemeToggle } from "@/components/ThemeToggle";
import { apiFetch } from "@/lib/api";

type Limits = { max_upload_mb: number; max_rows: number; max_columns: number; supported_formats: string[]; ai_enabled: boolean };

export default function SettingsPage() {
  const user = useUser();
  const [limits, setLimits] = useState<Limits | null>(null);

  useEffect(() => {
    apiFetch<Limits>("/api/v1/limits").then(setLimits).catch(() => setLimits(null));
  }, []);

  const rows: [string, React.ReactNode][] = [
    ["Account", user?.email ?? "…"],
    ["Theme", <span key="t" className="inline-flex items-center gap-2">Light / dark <ThemeToggle /></span>],
    ["Date format", "DD/MM/YYYY (dates like 03/04/2026 are read as 3 April)"],
    ["Number format", "Indian grouping (12,34,567)"],
    ["Upload limits", limits ? `${limits.max_upload_mb} MB · ${limits.max_rows.toLocaleString("en-IN")} rows · ${limits.max_columns} columns · ${limits.supported_formats.join(", ")}` : "…"],
    ["AI writing (Gemini)", limits ? (limits.ai_enabled ? "On — only summary numbers are sent, never your raw rows" : "Off — insights and answers use built-in rules") : "…"],
    ["Ask Your Data", "Up to 50 questions per day"],
    ["Privacy", "Your files, analyses and reports are private to your account."],
  ];

  return (
    <div className="fade-in max-w-2xl">
      <PageHeader title="Settings" />
      <dl className="divide-y divide-zinc-200 rounded-2xl border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
        {rows.map(([label, value]) => (
          <div key={label} className="flex flex-wrap justify-between gap-2 p-4 text-sm">
            <dt className="text-zinc-500">{label}</dt>
            <dd className="text-right font-medium">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
