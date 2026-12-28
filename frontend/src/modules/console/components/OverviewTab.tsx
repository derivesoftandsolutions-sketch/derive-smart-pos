"use client";
import { rupees } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { type ShopState, useStats } from "../api";

export const STATE_LABEL: Record<ShopState, string> = { new: "No plan yet", active: "Active", expiring: "Ending soon", grace: "Extra days", expired: "Ended", suspended: "Paused" };

function Tile({ id, label, value, hint }: { id: string; label: string; value: string | number; hint?: string }) {
  return <Card><CardContent className="pt-4"><p className="text-sm text-muted-foreground">{label}</p><p className="text-2xl font-semibold" data-testid={`stat-${id}`}>{value}</p>{hint && <p className="text-xs text-muted-foreground">{hint}</p>}</CardContent></Card>;
}

/** The numbers: how many shops, how many pay, what is coming in, who is about to leave. */
export function OverviewTab() {
  const { data: s } = useStats();
  if (!s) return <Skeleton className="h-64 w-full" />;
  const max = Math.max(1, ...s.months.map((m) => m.revenue_paise));
  return (
    <div className="space-y-4" data-testid="console-overview">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Tile id="shops" label="Shops" value={s.shops} hint={`${s.never_connected} not connected yet`} />
        <Tile id="paying" label="Paying now" value={s.paying} hint={`${s.by_state.expiring} ending within 14 days`} />
        <Tile id="expiring" label="Ending in 30 days" value={s.expiring_30} />
        <Tile id="lapsed" label="Ended or paused" value={s.by_state.expired + s.by_state.suspended} hint={`${s.by_state.grace} in extra days`} />
        <Tile id="rev-month" label="Received this month" value={rupees(s.revenue.month_paise)} />
        <Tile id="rev-year" label="Received this year" value={rupees(s.revenue.year_paise)} />
        <Tile id="rev-all" label="Received in all" value={rupees(s.revenue.all_paise)} />
        <Tile id="quiet" label="Not seen for 7 days" value={s.not_seen_7d} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card><CardHeader><CardTitle className="text-base">Last 6 months</CardTitle><CardDescription>New shops and money received.</CardDescription></CardHeader>
          <CardContent className="space-y-2">{s.months.map((m) => (
            <div key={m.month} className="grid grid-cols-[5rem_1fr_7rem] items-center gap-2 text-sm"><span className="text-muted-foreground">{m.month}</span>
              <div className="h-3 rounded bg-muted"><div className="h-3 rounded bg-indigo-500" style={{ width: `${(m.revenue_paise / max) * 100}%` }} /></div>
              <span className="text-right">{rupees(m.revenue_paise)}<span className="block text-xs text-muted-foreground">{m.new_shops} new</span></span></div>))}</CardContent></Card>
        <div className="space-y-4">
          <Card><CardHeader><CardTitle className="text-base">Shops by plan</CardTitle></CardHeader><CardContent className="space-y-1 text-sm" data-testid="plan-mix">
            {s.plans.length === 0 && <p className="text-muted-foreground">No paying shops yet.</p>}{s.plans.map((p) => <p key={p.plan} className="flex justify-between"><span>{p.plan}</span><b>{p.shops}</b></p>)}</CardContent></Card>
          <Card><CardHeader><CardTitle className="text-base">Busiest this month</CardTitle><CardDescription>Bills in the last 30 days.</CardDescription></CardHeader><CardContent className="space-y-1 text-sm">
            {s.busiest.length === 0 && <p className="text-muted-foreground">Nothing reported yet.</p>}{s.busiest.map((b) => <p key={b.id} className="flex justify-between"><span>{b.name}</span><b>{b.bills_30d}</b></p>)}</CardContent></Card>
        </div>
      </div>
    </div>
  );
}
