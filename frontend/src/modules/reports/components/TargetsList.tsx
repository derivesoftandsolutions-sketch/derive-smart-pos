"use client";
import { Check } from "lucide-react";
import { rupees } from "@/lib/utils";
import type { Targets } from "../api";

/** The shop's targets for the days shown: each one achieved, or how much profit is still needed. The profit pays them in listed order. */
export function TargetsList({ targets, compact = false }: { targets: Targets; compact?: boolean }) {
  if (targets.items.length === 0) return null;
  const done = targets.items.every((t) => t.covered);
  return (
    <div className={compact ? "mt-2 space-y-0.5 text-xs" : "space-y-2 text-sm"} data-testid="targets">
      {targets.items.map((t) => (
        <div key={t.key} className="flex items-center justify-between gap-3" data-testid="target-row">
          <span className="flex items-center gap-1.5">
            {t.covered ? <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden /> : <span className="inline-block h-3.5 w-3.5" aria-hidden />}
            {t.name} <span className="text-muted-foreground">{rupees(t.amount_paise)}</span>
          </span>
          <span className={t.covered ? "font-medium text-emerald-600" : "text-muted-foreground"}>
            {t.covered ? "achieved" : `${rupees(t.short_paise)} less to achieve`}
          </span>
        </div>
      ))}
      {!compact && (
        <>
          <div className="h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuemin={0} aria-valuemax={targets.total_paise} aria-valuenow={targets.achieved_paise}>
            <div className="h-full rounded-full bg-emerald-600" style={{ width: `${targets.total_paise ? Math.min(100, (targets.achieved_paise / targets.total_paise) * 100) : 0}%` }} />
          </div>
          <p className="text-muted-foreground" data-testid="targets-summary">
            {done ? `All targets achieved. ${rupees(targets.left_paise)} profit is left after them.` : `${rupees(targets.achieved_paise)} of ${rupees(targets.total_paise)} reached.`}
          </p>
        </>
      )}
    </div>
  );
}
