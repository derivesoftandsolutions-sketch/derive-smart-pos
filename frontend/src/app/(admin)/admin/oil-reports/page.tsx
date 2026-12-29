"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { OilReportView } from "@/modules/oilmill/components/OilReportView";

export default function Page() {
  return (
    <>
      <PageHeader title="Oil Reports" description="Yield, cost per litre, pack margins and job work income." />
      <OilReportView />
    </>
  );
}
