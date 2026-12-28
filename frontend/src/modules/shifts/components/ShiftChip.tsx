"use client";
import Link from "next/link";
import { useCurrentShift } from "../api";

/** A small badge in the header: is my shift open? Tap to go to the shift page. */
export function ShiftChip({ href }: { href: string }) {
  const { data } = useCurrentShift();
  if (data === undefined) return null;
  return (
    <Link href={href} data-testid="shift-chip" className={`rounded-full px-2 py-0.5 text-xs ${data ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-400" : "bg-amber-500/10 text-amber-700 dark:text-amber-400"}`}>
      {data ? "Shift open" : "No shift"}
    </Link>
  );
}
