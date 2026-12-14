"use client";

import { PageHeader, useUser } from "@/components/DashboardShell";

export default function ProfilePage() {
  const user = useUser();
  return (
    <>
      <PageHeader title="User Profile" />
      <dl className="max-w-md divide-y divide-zinc-200 rounded-2xl border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
        {[
          ["Name", user?.name],
          ["Email", user?.email],
        ].map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4 p-4 text-sm">
            <dt className="text-zinc-500">{label}</dt>
            <dd className="truncate font-medium">{value ?? "…"}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}
