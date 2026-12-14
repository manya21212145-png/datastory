import { Suspense } from "react";
import { DatasetPreview } from "./DatasetPreview";

// The dataset id comes from the URL, so the page streams in behind Suspense.
export default function DatasetPreviewPage() {
  return (
    <Suspense fallback={<div className="h-96 animate-pulse rounded-2xl bg-zinc-100 dark:bg-zinc-900" />}>
      <DatasetPreview />
    </Suspense>
  );
}
