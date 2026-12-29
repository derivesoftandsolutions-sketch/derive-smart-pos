"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { JobsView } from "@/modules/oilmill/components/JobsView";

export default function Page() {
  return (
    <>
      <PageHeader title="Job Work" description="A customer brings seed, you press it for a charge, and they collect the oil and cake." />
      <JobsView />
    </>
  );
}
