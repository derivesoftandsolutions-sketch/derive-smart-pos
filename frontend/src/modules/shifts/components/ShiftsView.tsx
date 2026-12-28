"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { ShiftHistory } from "./ShiftHistory";
import { ShiftPanel } from "./ShiftPanel";

export function ShiftsView() {
  return (
    <div className="space-y-6">
      <PageHeader title="Shift and cash drawer" description="Start with a float, count the drawer at the end, and see any shortage or extra." />
      <ShiftPanel />
      <h2 className="text-sm font-medium text-muted-foreground">Closed shifts</h2>
      <ShiftHistory />
    </div>
  );
}
