"use client";
import { useAccessRequests } from "@/modules/people/api";

/** A small round number on Manage People when new people wait for approval. Nothing when none wait. */
export function RequestsBadge() {
  const n = useAccessRequests().data?.requests.length ?? 0;
  if (!n) return null;
  return <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-amber-500 px-1.5 text-[11px] font-semibold text-white" data-testid="nav-requests" aria-label={`${n} waiting for approval`}>{n}</span>;
}
