"use client";
import { useUnread } from "@/modules/messages/api";

/** A small round number for the Messages menu item. Shows nothing when there is nothing unread. */
export function UnreadBadge({ className = "" }: { className?: string }) {
  const n = useUnread();
  if (!n) return null;
  return <span className={`inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-rose-500 px-1.5 text-[11px] font-semibold text-white ${className}`} data-testid="nav-unread" aria-label={`${n} unread messages`}>{n > 99 ? "99+" : n}</span>;
}
