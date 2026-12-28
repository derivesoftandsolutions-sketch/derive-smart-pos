"use client";
import { useState } from "react";
import { Check, ListFilter } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export type PeriodKey = "today" | "yesterday" | "week" | "custom";
export interface Period { key: PeriodKey; from: string; to: string }

const iso = (d: Date) => d.toLocaleDateString("en-CA"); // yyyy-mm-dd in the shop's own time
const ago = (n: number) => { const d = new Date(); d.setDate(d.getDate() - n); return iso(d); };

export const PERIOD_LABEL: Record<PeriodKey, string> = { today: "Today", yesterday: "Yesterday", week: "Last 7 days", custom: "Custom range" };

/** The period for a preset; "custom" needs the two dates. */
export function periodOf(key: PeriodKey, from?: string, to?: string): Period {
  if (key === "yesterday") return { key, from: ago(1), to: ago(1) };
  if (key === "week") return { key, from: ago(6), to: iso(new Date()) };
  if (key === "custom") return { key, from: from ?? iso(new Date()), to: to ?? iso(new Date()) };
  return { key: "today", from: iso(new Date()), to: iso(new Date()) };
}

export const periodText = (p: Period) =>
  p.key === "custom" ? (p.from === p.to ? p.from : `${p.from} to ${p.to}`) : PERIOD_LABEL[p.key];

/** A filter icon that opens: Today, Yesterday, Last 7 days or a custom date range. One component for every card that has a period. */
export function PeriodFilter({ value, onChange }: { value: Period; onChange: (p: Period) => void }) {
  const [open, setOpen] = useState(false);
  const [from, setFrom] = useState(value.from);
  const [to, setTo] = useState(value.to);
  const [custom, setCustom] = useState(value.key === "custom");
  const pick = (k: Exclude<PeriodKey, "custom">) => { onChange(periodOf(k)); setCustom(false); setOpen(false); };
  const bad = !from || !to || from > to;
  return (
    <Popover open={open} onOpenChange={(o) => { setOpen(o); if (o) { setFrom(value.from); setTo(value.to); setCustom(value.key === "custom"); } }}>
      <PopoverTrigger asChild>
        <Button variant="outline" size="sm" className="gap-1.5" aria-label="Change the period" data-testid="period-filter"><ListFilter className="h-4 w-4" /><span className="text-xs">{periodText(value)}</span></Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-64 space-y-1 p-2" data-testid="period-menu">
        {(["today", "yesterday", "week"] as const).map((k) => (
          <button key={k} type="button" onClick={() => pick(k)} data-testid={`period-${k}`}
            className="flex w-full items-center justify-between rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted">{PERIOD_LABEL[k]}{value.key === k && <Check className="h-4 w-4" />}</button>
        ))}
        <button type="button" onClick={() => setCustom((c) => !c)} data-testid="period-custom"
          className="flex w-full items-center justify-between rounded-md px-3 py-2 text-sm transition-colors hover:bg-muted">Custom range{value.key === "custom" && <Check className="h-4 w-4" />}</button>
        {custom && (
          <div className="space-y-2 border-t px-1 pt-2">
            <label className="block text-xs text-muted-foreground">From<Input type="date" aria-label="Period from" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></label>
            <label className="block text-xs text-muted-foreground">To<Input type="date" aria-label="Period to" value={to} min={from || undefined} max={iso(new Date())} onChange={(e) => setTo(e.target.value)} /></label>
            <Button className="w-full" size="sm" disabled={bad} onClick={() => { onChange(periodOf("custom", from, to)); setOpen(false); }} data-testid="period-apply">Show</Button>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
}
