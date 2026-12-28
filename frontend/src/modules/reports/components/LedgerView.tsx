"use client";
import { useState } from "react";
import { Download, Lock } from "lucide-react";
import { ApiError } from "@/lib/api";
import { rupees } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useBusiness } from "@/modules/store/api";
import { TargetsList } from "./TargetsList";
import { type Ledger, type LedgerGroup, ledgerQuery, useLedger } from "../api";

const iso = (d: Date) => d.toLocaleDateString("en-CA"); // yyyy-mm-dd in the shop's own time
const daysAgo = (n: number) => { const d = new Date(); d.setDate(d.getDate() - n); return iso(d); };
const monthStart = () => { const d = new Date(); d.setDate(1); return iso(d); };
const dayName = (s: string) => new Date(s + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
const qty = (m: number) => (m / 1000).toLocaleString("en-IN", { maximumFractionDigits: 3 });

const PRESETS = [
  { label: "Today", range: () => [iso(new Date()), iso(new Date())] },
  { label: "Yesterday", range: () => [daysAgo(1), daysAgo(1)] },
  { label: "7 days", range: () => [daysAgo(6), iso(new Date())] },
  { label: "30 days", range: () => [daysAgo(29), iso(new Date())] },
  { label: "This month", range: () => [monthStart(), iso(new Date())] },
] as const;

/** Sales and profit by day or by product, for any period, with a CSV download. Profit is before GST. */
export function LedgerView() {
  const biz = useBusiness();
  const [from, setFrom] = useState(daysAgo(29));
  const [to, setTo] = useState(iso(new Date()));
  const [group, setGroup] = useState<LedgerGroup>("day");
  const q = useLedger(from, to, group);
  const d = q.data;
  const locked = q.error instanceof ApiError && q.error.code === "FEATURE_LOCKED";
  const showProfit = d?.totals.profit_paise !== undefined;

  if (locked) return (
    <>
      <Card className="max-w-xl" data-testid="ledger-locked"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Reports are not included in your plan. Ask to add them.</p></CardContent></Card>
    </>
  );

  const tiles = d ? [
    { id: "sold", label: "Sold", value: rupees(d.totals.total_paise) },
    ...(showProfit ? [{ id: "profit", label: "Profit (before GST)", value: rupees(d.totals.profit_paise ?? 0) }] : []),
    { id: "bills", label: "Bills", value: `${d.totals.bills}${d.totals.cancelled ? ` (+${d.totals.cancelled} cancelled)` : ""}` },
    { id: "gst", label: "GST collected", value: rupees(d.totals.tax_paise) },
    ...(d.returns?.count ? [{ id: "returns", label: `Returned (${d.returns.count} credit note${d.returns.count > 1 ? "s" : ""})`, value: rupees(d.returns.total_paise) }, { id: "net", label: "Sold after returns", value: rupees(d.totals.net_total_paise ?? d.totals.total_paise) }] : []),
  ] : [];

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Input type="date" aria-label="From" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} className="w-40" />
        <Input type="date" aria-label="To" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} className="w-40" />
        {PRESETS.map((p) => <Button key={p.label} variant="outline" size="sm" onClick={() => { const [a, b] = p.range(); setFrom(a); setTo(b); }}>{p.label}</Button>)}
        <Button variant="outline" size="sm" asChild><a href={`/api/reports/ledger.csv?${ledgerQuery(from, to, group)}`} download data-testid="csv"><Download className="mr-2 h-4 w-4" />Download CSV</a></Button>
        <Tabs value={group} onValueChange={(v) => setGroup(v as LedgerGroup)} className="ml-auto"><TabsList><TabsTrigger value="day">By day</TabsTrigger><TabsTrigger value="product">By product</TabsTrigger><TabsTrigger value="cashier">By cashier</TabsTrigger><TabsTrigger value="counter">By counter</TabsTrigger><TabsTrigger value="payment">By payment</TabsTrigger></TabsList></Tabs>
      </div>

      <div className="mb-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {!d ? [0, 1, 2, 3].map((n) => <Skeleton key={n} className="h-20" />) : tiles.map((t) => t.id === "profit" && d.expenses ? <ProfitCard key={t.id} d={d} /> : (
          <Card key={t.id}><CardContent className="pt-4"><p className="text-sm text-muted-foreground">{t.label}</p><p className="text-2xl font-semibold" data-testid={`ledger-${t.id}`}>{t.value}</p>
            {t.id === "profit" && !!d.totals.unknown_lines && <p className="text-xs text-muted-foreground">{d.totals.unknown_lines} line{d.totals.unknown_lines > 1 ? "s" : ""} without a {biz.costWord} are left out.</p>}</CardContent></Card>
        ))}
      </div>

      <Card><CardContent className="p-0">
        {!d ? <Skeleton className="h-48 w-full" /> : d.rows.length === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="ledger-empty">No sales in this period.</p> : (
          <Table data-testid="ledger-table">
            <TableHeader>
              {group === "day"
                ? <TableRow><TableHead>Date</TableHead><TableHead className="text-right">Bills</TableHead><TableHead className="text-right">Discount</TableHead><TableHead className="text-right">GST</TableHead><TableHead className="text-right">Sold</TableHead>{showProfit && <TableHead className="text-right">Profit</TableHead>}</TableRow>
                : group === "payment"
                ? <TableRow><TableHead>Payment</TableHead><TableHead className="text-right">Bills</TableHead><TableHead className="text-right">Sold</TableHead><TableHead className="text-right">Share</TableHead></TableRow>
                : group === "cashier" || group === "counter"
                ? <TableRow><TableHead>{group === "counter" ? "Counter" : "Cashier"}</TableHead><TableHead className="text-right">Bills</TableHead><TableHead className="text-right">Discount</TableHead><TableHead className="text-right">Cash</TableHead><TableHead className="text-right">UPI</TableHead><TableHead className="text-right">Card</TableHead><TableHead className="text-right">Udhaar</TableHead><TableHead className="text-right">Sold</TableHead>{showProfit && <TableHead className="text-right">Profit</TableHead>}</TableRow>
                : <TableRow><TableHead>Item</TableHead><TableHead className="text-right">Quantity</TableHead><TableHead className="text-right">Sold</TableHead>{showProfit && <TableHead className="text-right">Profit</TableHead>}</TableRow>}
            </TableHeader>
            <TableBody>
              {d.rows.map((r) => group === "payment" ? (
                <TableRow key={r.method} data-testid="payment-row">
                  <TableCell className="font-medium">{r.name}</TableCell><TableCell className="text-right">{r.bills}</TableCell>
                  <TableCell className="text-right font-medium">{rupees(r.total_paise)}</TableCell><TableCell className="text-right">{((r.share_bp ?? 0) / 100).toFixed(1)}%</TableCell>
                </TableRow>
              ) : group === "cashier" || group === "counter" ? (
                <TableRow key={(group === "counter" ? r.counter_id : r.cashier_id) || r.name} data-testid={`${group}-row`}>
                  <TableCell className="whitespace-normal font-medium">{r.name}</TableCell><TableCell className="text-right">{r.bills}{!!r.cancelled && <span className="text-xs text-muted-foreground"> (+{r.cancelled} cancelled)</span>}</TableCell>
                  <TableCell className="text-right">{rupees(r.discount_paise ?? 0)}</TableCell><TableCell className="text-right">{rupees(r.cash_paise ?? 0)}</TableCell><TableCell className="text-right">{rupees(r.upi_paise ?? 0)}</TableCell>
                  <TableCell className="text-right">{rupees(r.card_paise ?? 0)}</TableCell><TableCell className="text-right">{rupees(r.credit_paise ?? 0)}</TableCell><TableCell className="text-right font-medium">{rupees(r.total_paise)}</TableCell>
                  {showProfit && <TableCell className="text-right">{rupees(r.profit_paise ?? 0)}</TableCell>}
                </TableRow>
              ) : group === "day" ? (
                <TableRow key={r.date}>
                  <TableCell>{dayName(r.date ?? "")}</TableCell><TableCell className="text-right">{r.bills}{!!r.cancelled && <span className="text-xs text-muted-foreground"> (+{r.cancelled} cancelled)</span>}</TableCell>
                  <TableCell className="text-right">{rupees(r.discount_paise ?? 0)}</TableCell><TableCell className="text-right">{rupees(r.tax_paise ?? 0)}</TableCell><TableCell className="text-right font-medium">{rupees(r.total_paise)}</TableCell>
                  {showProfit && <TableCell className="text-right">{rupees(r.profit_paise ?? 0)}</TableCell>}
                </TableRow>
              ) : (
                <TableRow key={`${r.code}-${r.name}`}>
                  <TableCell className="whitespace-normal">{r.name}{r.code && <span className="text-xs text-muted-foreground"> · {r.code}</span>}</TableCell><TableCell className="text-right">{qty(r.qty_milli ?? 0)}</TableCell>
                  <TableCell className="text-right font-medium">{rupees(r.total_paise)}</TableCell>
                  {showProfit && <TableCell className="text-right">{rupees(r.profit_paise ?? 0)}{!!r.unknown_lines && <span className="text-xs text-muted-foreground"> *</span>}</TableCell>}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent></Card>
      {d && group === "product" && showProfit && d.rows.some((r) => r.unknown_lines) && <p className="mt-2 text-xs text-muted-foreground">* some sales of this item had no {biz.costWord}, so its profit is partial.</p>}
      {d && <p className="mt-3 text-sm text-muted-foreground" data-testid="ledger-pay">Cash {rupees(d.by_pay.cash)} · UPI {rupees(d.by_pay.upi)} · Card {rupees(d.by_pay.card)} · Udhaar bills {rupees(d.by_pay.credit)}{d.by_pay.wallet > 0 && <> · Store credit {rupees(d.by_pay.wallet)}</>}{d.by_pay.giftcard > 0 && <> · Gift card {rupees(d.by_pay.giftcard)}</>}</p>}
    </>
  );
}

/** Profit, then profit after expenses. Hover (or tab to) the card to see every expense that was taken off. */
function ProfitCard({ d }: { d: Ledger }) {
  const biz = useBusiness();
  const gross = d.totals.profit_paise ?? 0;
  const net = d.totals.net_profit_paise ?? gross;
  const ex = d.expenses!;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Card tabIndex={0} className="cursor-help focus-visible:ring-2 focus-visible:ring-ring" data-testid="profit-card">
          <CardContent className="pt-4">
            <p className="text-sm text-muted-foreground">Profit (before GST)</p>
            <p className="text-2xl font-semibold"><span data-testid="ledger-profit">{rupees(gross)}</span>
              <span className="mx-2 text-muted-foreground">|</span><span className="text-sm font-normal text-muted-foreground">after expenses </span>
              <span className={net < 0 ? "text-destructive" : "text-emerald-600"} data-testid="ledger-net">{rupees(net)}</span></p>
            {!!d.totals.unknown_lines && <p className="text-xs text-muted-foreground">{d.totals.unknown_lines} line{d.totals.unknown_lines > 1 ? "s" : ""} without a {biz.costWord} are left out.</p>}
            {d.targets && <TargetsList targets={d.targets} compact />}
          </CardContent>
        </Card>
      </TooltipTrigger>
      <TooltipContent side="bottom" className="w-72 space-y-1 p-3 text-sm" data-testid="expense-tip">
        <p className="flex justify-between gap-4 opacity-80"><span>{biz.costLabel} of goods (already in profit)</span><span>{rupees(ex.purchase_paise)}</span></p>
        <div className="my-1 border-t border-background/30" />
        {ex.items.length === 0 ? <p>No expenses entered for this period.</p> : ex.items.map((i) => <p key={i.key} className="flex justify-between gap-4"><span>{i.label}</span><span>-{rupees(i.amount_paise)}</span></p>)}
        <p className="mt-1 flex justify-between gap-4 border-t border-background/30 pt-1 font-semibold"><span>All expenses</span><span>-{rupees(ex.total_paise)}</span></p>
      </TooltipContent>
    </Tooltip>
  );
}
