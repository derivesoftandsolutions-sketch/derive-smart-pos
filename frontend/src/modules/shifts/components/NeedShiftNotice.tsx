"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCurrentShift, useShiftsSettings } from "../api";

/** On the billing screen: when the shop requires an open shift and this person has none, say so (the server refuses the bill anyway). */
export function NeedShiftNotice() {
  const settings = useShiftsSettings();
  const shift = useCurrentShift();
  const href = usePathname().startsWith("/cashier") ? "/cashier/shifts" : "/admin/shifts";
  if (!settings.data?.require_shift || shift.data !== null) return null;
  return (
    <p className="rounded-md border border-amber-500/40 bg-amber-500/10 p-2 text-sm" data-testid="need-shift">
      Start your shift before billing. <Link href={href} className="font-medium underline">Open shift</Link>
    </p>
  );
}
