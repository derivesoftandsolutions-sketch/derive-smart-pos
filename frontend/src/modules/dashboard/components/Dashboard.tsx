"use client";
import { PackingAlertCard } from "@/modules/oilmill/components/PackingAlertCard";
import Link from "next/link";
import { AlertTriangle, HandCoins, Receipt, TrendingUp, Wallet } from "lucide-react";
import { rupees } from "@/lib/utils";
import { useAuth } from "@/store/auth.store";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/shared/PageHeader";
import { PAY_LABEL, when } from "@/modules/sales/components/InvoiceDialog";
import { useCustomers } from "@/modules/customers/api";
import { useLedger } from "@/modules/reports/api";
import { ProfitLossCard } from "@/modules/reports/components/ProfitLossCard";
import { TargetsList } from "@/modules/reports/components/TargetsList";
import { useBusiness } from "@/modules/store/api";
import { LicenceBanner } from "@/modules/licence/components/LicenceBanner";
import { CaReminder } from "@/modules/gst/components/CaReminder";
import { useLowStock, useSummary } from "../api";

const day = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short" });

/** Today's overview. Shared by the admin and cashier dashboards; a cashier sees only their own bills and no profit. */
export function Dashboard({ invoicesHref, productEditHref }: { invoicesHref: string; productEditHref?: (id: string) => string }) {
  const user = useAuth((s) => s.user);
  const biz = useBusiness();
  const canSeeProducts = useAuth((s) => s.can("catalog.view"));
  const { data: s, isLoading } = useSummary();
  const low = useLowStock(canSeeProducts);
  const canCustomers = useAuth((s) => s.can("customers.use"));
  const owed = useCustomers({ q: "", due: true, limit: 1 }, canCustomers);
  const canTargets = useAuth((s) => s.can("reports.view") && s.can("catalog.edit"));
  const todayIso = new Date().toLocaleDateString("en-CA");
  const goals = useLedger(todayIso, todayIso, "day", canTargets);
  const t = s?.today;
  const max = Math.max(1, ...(s?.week.map((d) => d.total_paise) ?? [0]));

  const tiles = [
    { label: "Sold today", value: t && rupees(t.total_paise), icon: Wallet, id: "sold" },
    { label: "Bills today", value: t && String(t.bills), icon: Receipt, id: "bills" },
    ...(t?.profit_paise !== undefined ? [{ label: "Your profit today", value: rupees(t.profit_paise), icon: TrendingUp, id: "profit" }] : []),
    ...(owed.data ? [{ label: "To collect (udhaar)", value: rupees(owed.data.total_due_paise), icon: HandCoins, id: "udhaar" }] : []),
    { label: "Low on stock", value: canSeeProducts ? (low.data ? String(low.data.total) : undefined) : "–", icon: AlertTriangle, id: "low" },
  ];

  return (
    <>
      <PageHeader title={`Welcome, ${user?.display_name ?? ""}`} description="Today's overview." />
      <LicenceBanner />
      <CaReminder />
      <PackingAlertCard />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {tiles.map(({ label, value, icon: Icon, id }) => (
          <Card key={id}>
            <CardHeader className="flex flex-row items-center justify-between pb-2"><CardTitle className="text-sm font-medium">{label}</CardTitle><Icon className="h-4 w-4 text-muted-foreground" /></CardHeader>
            <CardContent>{isLoading ? <Skeleton className="h-9 w-24" /> : <p className="text-3xl font-semibold" data-testid={`tile-${id}`}>{value ?? "–"}</p>}
              {id === "profit" && !!t?.profit_unknown_lines && <p className="mt-1 text-xs text-muted-foreground">{t.profit_unknown_lines} item{t.profit_unknown_lines > 1 ? "s" : ""} without a {biz.costWord} are left out.</p>}
              {id === "sold" && !!t && t.cancelled > 0 && <p className="mt-1 text-xs text-muted-foreground">{t.cancelled} cancelled bill{t.cancelled > 1 ? "s" : ""} not counted.</p>}
            </CardContent>
          </Card>
        ))}
      </div>

      {canTargets && <div className="mt-6"><ProfitLossCard /></div>}
      {canTargets && goals.data?.targets && goals.data.targets.items.length > 0 && (
        <Card className="mt-6" data-testid="targets-card">
          <CardHeader><CardTitle className="text-base">Today's targets</CardTitle><CardDescription>Today's profit of {rupees(goals.data.totals.profit_paise ?? 0)} pays these in order. Each is its monthly amount divided by the days of the month.</CardDescription></CardHeader>
          <CardContent><TargetsList targets={goals.data.targets} /></CardContent>
        </Card>
      )}
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle className="text-base">Last 7 days</CardTitle><CardDescription>Sales per day, without cancelled bills.</CardDescription></CardHeader>
          <CardContent>
            <div className="flex h-40 items-end gap-2" role="img" aria-label="Sales for the last 7 days" data-testid="week-chart">
              {s?.week.map((d) => (
                <div key={d.date} className="flex h-full flex-1 flex-col items-center gap-1">
                  <span className="h-4 text-[10px] text-muted-foreground">{d.total_paise ? rupees(d.total_paise) : ""}</span>
                  <div className="flex w-full flex-1 items-end"><div className="w-full rounded-t bg-primary/80" style={{ height: `${Math.max(2, (d.total_paise / max) * 100)}%` }} /></div>
                  <span className="text-xs text-muted-foreground">{day(d.date)}</span>
                </div>
              ))}
            </div>
            {t && (
              <div className="mt-4 flex flex-wrap gap-4 text-sm" data-testid="by-pay">
                {(["cash", "upi", "card", "credit", "wallet", "giftcard"] as const).map((m) => <span key={m}><span className="text-muted-foreground">{PAY_LABEL[m]} today </span><b>{rupees(t.by_pay[m])}</b></span>)}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="text-base">Low on stock</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-sm" data-testid="low-list">
            {!canSeeProducts ? <p className="text-muted-foreground">Not available for your role.</p>
              : !low.data ? <Skeleton className="h-24 w-full" />
              : low.data.products.length === 0 ? <p className="text-muted-foreground">Everything is in stock.</p>
              : low.data.products.map((p) => {
                const row = (<><span className="truncate">{p.name}</span><Badge variant={p.out_of_stock ? "destructive" : "secondary"}>{p.stock} {p.unit}</Badge></>);
                return productEditHref ? <Link key={p.id} href={productEditHref(p.id)} className="flex items-center justify-between gap-2 hover:underline">{row}</Link>
                  : <div key={p.id} className="flex items-center justify-between gap-2">{row}</div>;
              })}
            {!!low.data && low.data.total > low.data.products.length && <p className="text-xs text-muted-foreground">and {low.data.total - low.data.products.length} more</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="text-base">Best sellers today</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-sm" data-testid="best">
            {!s ? <Skeleton className="h-24 w-full" /> : s.best_sellers.length === 0 ? <p className="text-muted-foreground">No sales yet today.</p>
              : s.best_sellers.map((b) => <div key={b.name} className="flex justify-between gap-2"><span className="truncate">{b.name}</span><b>{rupees(b.total_paise)}</b></div>)}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between"><CardTitle className="text-base">Recent bills</CardTitle><Link href={invoicesHref} className="text-sm text-primary hover:underline">All bills</Link></CardHeader>
          <CardContent className="space-y-2 text-sm" data-testid="recent">
            {!s ? <Skeleton className="h-24 w-full" /> : s.recent.length === 0 ? <p className="text-muted-foreground">No bills yet.</p>
              : s.recent.map((i) => (
                <div key={i.id} className="flex items-center justify-between gap-2">
                  <span><b>{i.number}</b> <span className="text-muted-foreground">{when(i.created_at)} · {PAY_LABEL[i.pay_method]}</span></span>
                  <span className="flex items-center gap-2">{i.status === "cancelled" && <Badge variant="destructive">Cancelled</Badge>}{rupees(i.total_paise)}</span>
                </div>
              ))}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
