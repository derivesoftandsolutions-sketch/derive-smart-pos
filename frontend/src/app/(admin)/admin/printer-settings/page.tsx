"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { PrinterSettingsForm } from "@/modules/printing/components/PrinterSettingsForm";

export default function Page() {
  return (
    <>
      <PageHeader title="Printer Settings" description="Connect your receipt printer and choose how bills are printed." />
      <PrinterSettingsForm />
    </>
  );
}
