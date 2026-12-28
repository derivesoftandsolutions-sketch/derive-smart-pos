"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { GstView } from "@/modules/gst/components/GstView";

export default function Page() {
  return (
    <>
      <PageHeader title="GST" description="Tax collected on your sales, split into CGST, SGST and IGST, in the tables the GST return asks for." />
      <GstView />
    </>
  );
}
