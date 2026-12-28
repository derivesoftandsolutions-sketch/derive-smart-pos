"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { BatchesView } from "@/modules/oilmill/components/BatchesView";

export default function Page() {
  return (
    <>
      <PageHeader title="Batches" description="Each pressing: seed in, oil and cake out, and what one unit of oil cost." />
      <BatchesView />
    </>
  );
}
