"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { VariantsView } from "@/modules/oilmill/components/VariantsView";

export default function Page() {
  return (
    <>
      <PageHeader title="Variants" description="Pack sizes of your oils. Fill bulk oil into bottles and cans, and see what each pack costs." />
      <VariantsView />
    </>
  );
}
