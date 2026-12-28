"use client";
import { CountersView } from "@/modules/counters/components/CountersView";

export default function Page() {
  return (
    <div className="space-y-4">
      <div><h1 className="text-2xl font-semibold">Counters</h1><p className="text-sm text-muted-foreground">Connect phones, tablets or monitors for billing and see who is on each one.</p></div>
      <CountersView />
    </div>
  );
}
