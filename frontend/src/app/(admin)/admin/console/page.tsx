"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { ConsoleView } from "@/modules/console/components/ConsoleView";

export default function Page() {
  return (
    <>
      <PageHeader title="Developer console" description="Every shop, its subscription and payments, your plans, messages to shops, and the numbers." />
      <ConsoleView />
    </>
  );
}
