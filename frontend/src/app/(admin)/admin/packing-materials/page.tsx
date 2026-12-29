"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { MaterialsView } from "@/modules/oilmill/components/MaterialsView";

export default function Page() {
  return (
    <>
      <PageHeader title="Packing Materials" description="Bottles and cans in stock. Filling uses them up, and a warning shows when they run low." />
      <MaterialsView />
    </>
  );
}
