"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { RatesView } from "@/modules/oilmill/components/RatesView";

export default function Page() {
  return (
    <>
      <PageHeader title="Oil Expeller Charges" description="What you charge per kg to press a customer's own seed." />
      <RatesView />
    </>
  );
}
