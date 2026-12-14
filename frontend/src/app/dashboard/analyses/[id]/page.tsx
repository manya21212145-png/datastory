import { Suspense } from "react";
import { Workspace } from "@/components/analysis/Workspace";

// The analysis id comes from the URL, so the workspace streams in behind Suspense.
export default function AnalysisPage() {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-2xl bg-zinc-100 dark:bg-zinc-900" />}>
      <Workspace />
    </Suspense>
  );
}
