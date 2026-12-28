"use client";
import { useState } from "react";
import { Download, Lock } from "lucide-react";
import { ApiError } from "@/lib/api";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { type PurchaseGroup, useDayExpenses, usePurchaseReport, useStockReport } from "../api";

const iso = (d: Date) => d.toLocaleDateString("en-CA");
const daysAgo = (n: number) => { const d = new Date(); d.setDate(d.getDate() - n); return iso(d); };
const monthStart = () => { const d = new Date(); d.setDate(1); return iso(d); };
const dayName = (s: string) => new Date(s + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
const qty = (m: number) => (m / 1000).toLocaleString("en-IN", { maximumFractionDigits: 3 });
const PRESETS = [
  { label: "Today", range: () => [iso(new Date()), iso(new Date())] },
  { label: "7 days", range: () => [daysAgo(6), iso(new Date())] },
  { label: "30 days", range: () => [daysAgo(29), iso(new Date())] },
  { label: "This month", range: () => [monthStart(), iso(new Date())] },
] as const;

const isLocked = (e: unknown) => e instanceof ApiError && e.code === "FEATURE_LOCKED";
function Locked({ what }: { what: string }) {
  return <Card className="max-w-xl" data-testid="report-locked"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">{what} are not included in your plan. Ask to add them.</p></CardContent></Card>;
}
function Tile({ id, label, value }: { id: string; label: string; value: string }) {
  return <Card><CardContent className="pt-4"><p className="text-sm text-muted-foreground">{label}</p><p className="text-2xl font-semibold" data-testid={`rep-${id}`}>{value}</p></CardContent></Card>;
}
function Range({ from, to, setFrom, setTo, csv }: { from: string; to: string; setFrom: (s: string) => void; setTo: (s: string) => void; csv: string }) {
  return (
    <>
      <Input type="date" aria-label="From" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} className="w-40" />
      <Input type="date" aria-label="To" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} className="w-40" />
      {PRESETS.map((p) => <Button key={p.label} variant="outline" size="sm" onClick={() => { const [a, b] = p.range(); setFrom(a); setTo(b); }}>{p.label}</Button>)}
      <Button variant="outline" size="sm" asChild><a href={csv} download data-testid="csv"><Download className="mr-2 h-4 w-4" />Download CSV</a></Button>
    </>
  );
}

/** What is on the shelf and what it is worth at the purchase price. Needs catalog.edit to see prices; others see quantities only. */
export function StockReport() {
  const [low, setLow] = useState(false);
  const q = useStockReport(low);
  const d = q.data;
  if (isLocked(q.error)) return <Locked what="Reports" />;
  const value = d?.totals.value_paise;
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Tabs value={low ? "low" : "all"} onValueChange={(v) => setLow(v === "low")}><TabsList><TabsTrigger value="all">All items</TabsTrigger><TabsTrigger value="low">Running low</TabsTrigger></TabsList></Tabs>
        <Button variant="outline" size="sm" asChild><a href="/api/reports/stock.csv" download data-testid="csv"><Download className="mr-2 h-4 w-4" />Download CSV</a></Button>
      </div>
      <div className="mb-4 grid gap-4 sm:grid-cols-3">
        {!d ? [0, 1, 2].map((n) => <Skeleton key={n} className="h-20" />) : <>
          {value !== undefined && <Tile id="stock-value" label="Stock value (at purchase price)" value={rupees(value)} />}
          <Tile id="stock-items" label="Items counted" value={String(d.totals.items)} />
          <Tile id="stock-low" label="Running low" value={String(d.totals.low)} />
        </>}
      </div>
      <Card><CardContent className="p-0">
        {!d ? <Skeleton className="h-48 w-full" /> : d.rows.length === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="report-empty">{low ? "Nothing is running low." : "No items with stock counting yet."}</p> : (
          <Table data-testid="stock-table">
            <TableHeader><TableRow><TableHead>Item</TableHead><TableHead>Category</TableHead><TableHead className="text-right">In stock</TableHead><TableHead className="text-right">Reorder at</TableHead>{value !== undefined && <><TableHead className="text-right">Price</TableHead><TableHead className="text-right">Value</TableHead></>}</TableRow></TableHeader>
            <TableBody>
              {d.rows.map((r) => (
                <TableRow key={`${r.code}-${r.name}`} data-testid="stock-row">
                  <TableCell className="whitespace-normal">{r.name}{r.code && <span className="text-xs text-muted-foreground"> · {r.code}</span>}{r.low && <Badge variant="destructive" className="ml-2">Low</Badge>}</TableCell>
                  <TableCell>{r.category || "—"}</TableCell><TableCell className="text-right">{qty(r.stock_milli)} {r.unit}</TableCell><TableCell className="text-right">{qty(r.reorder_milli)}</TableCell>
                  {value !== undefined && <><TableCell className="text-right">{r.cost_paise == null ? "—" : rupees(r.cost_paise)}</TableCell><TableCell className="text-right font-medium">{r.value_paise == null ? "—" : rupees(r.value_paise)}</TableCell></>}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent></Card>
      {!!d?.totals.no_cost && <p className="mt-2 text-xs text-muted-foreground">{d.totals.no_cost} item{d.totals.no_cost > 1 ? "s" : ""} in stock have no purchase price, so they are not in the value.</p>}
    </>
  );
}

/** What was bought in the period: by day, by supplier or by item, with how much is still owed. */
export function PurchaseReport() {
  const [from, setFrom] = useState(daysAgo(29));
  const [to, setTo] = useState(iso(new Date()));
  const [group, setGroup] = useState<PurchaseGroup>("day");
  const q = usePurchaseReport(from, to, group);
  const d = q.data;
  if (isLocked(q.error)) return <Locked what="Reports" />;
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Range from={from} to={to} setFrom={setFrom} setTo={setTo} csv={`/api/reports/purchases.csv?from=${from}&to=${to}&group=${group}`} />
        <Tabs value={group} onValueChange={(v) => setGroup(v as PurchaseGroup)} className="ml-auto"><TabsList><TabsTrigger value="day">By day</TabsTrigger><TabsTrigger value="supplier">By supplier</TabsTrigger><TabsTrigger value="item">By item</TabsTrigger></TabsList></Tabs>
      </div>
      <div className="mb-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {!d ? [0, 1, 2, 3].map((n) => <Skeleton key={n} className="h-20" />) : <>
          <Tile id="pur-total" label="Bought" value={rupees(d.totals.total_paise)} /><Tile id="pur-count" label="Purchases" value={String(d.totals.count)} />
          <Tile id="pur-paid" label="Paid" value={rupees(d.totals.paid_paise)} /><Tile id="pur-due" label="Still owed" value={rupees(d.totals.due_paise)} />
        </>}
      </div>
      <Card><CardContent className="p-0">
        {!d ? <Skeleton className="h-48 w-full" /> : d.rows.length === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="report-empty">No purchases in this period.</p> : (
          <Table data-testid="purchase-table">
            <TableHeader>{group === "item"
              ? <TableRow><TableHead>Item</TableHead><TableHead className="text-right">Quantity</TableHead><TableHead className="text-right">Average price</TableHead><TableHead className="text-right">Total</TableHead></TableRow>
              : <TableRow><TableHead>{group === "day" ? "Date" : "Supplier"}</TableHead><TableHead className="text-right">Purchases</TableHead><TableHead className="text-right">Paid</TableHead><TableHead className="text-right">Still owed</TableHead><TableHead className="text-right">Total</TableHead></TableRow>}</TableHeader>
            <TableBody>
              {d.rows.map((r) => group === "item" ? (
                <TableRow key={r.name} data-testid="purchase-row"><TableCell className="whitespace-normal">{r.name}</TableCell><TableCell className="text-right">{qty(r.qty_milli ?? 0)}</TableCell><TableCell className="text-right">{rupees(r.avg_cost_paise ?? 0)}</TableCell><TableCell className="text-right font-medium">{rupees(r.total_paise)}</TableCell></TableRow>
              ) : (
                <TableRow key={r.date ?? r.name} data-testid="purchase-row"><TableCell className="whitespace-normal">{group === "day" ? dayName(r.date ?? "") : r.name}</TableCell><TableCell className="text-right">{r.count}</TableCell><TableCell className="text-right">{rupees(r.paid_paise ?? 0)}</TableCell><TableCell className="text-right">{rupees(r.due_paise ?? 0)}</TableCell><TableCell className="text-right font-medium">{rupees(r.total_paise)}</TableCell></TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent></Card>
    </>
  );
}

/** What each day cost besides the goods: the monthly expenses cut into day-shares, plus electricity per unit sold that day. */
export function DayExpensesReport() {
  const [from, setFrom] = useState(monthStart());
  const [to, setTo] = useState(iso(new Date()));
  const q = useDayExpenses(from, to);
  const d = q.data;
  if (isLocked(q.error)) return <Locked what="Expenses" />;
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2"><Range from={from} to={to} setFrom={setFrom} setTo={setTo} csv={`/api/reports/expenses.csv?from=${from}&to=${to}`} /></div>
      <div className="mb-4 grid gap-4 sm:grid-cols-3">
        {!d ? [0, 1, 2].map((n) => <Skeleton key={n} className="h-20" />) : <>
          <Tile id="exp-total" label="Expenses" value={rupees(d.totals.total_paise)} /><Tile id="exp-sold" label="Sold" value={rupees(d.totals.sales_paise)} />
          <Tile id="exp-avg" label="Average a day" value={rupees(d.rows.length ? Math.round(d.totals.total_paise / d.rows.length) : 0)} />
        </>}
      </div>
      <Card><CardContent className="p-0">
        {!d ? <Skeleton className="h-48 w-full" /> : d.totals.total_paise === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="report-empty">No expenses are set for these days. Add them in “Add Expenses”.</p> : (
          <Table data-testid="expense-table">
            <TableHeader><TableRow><TableHead>Date</TableHead><TableHead className="text-right">Monthly costs (day share)</TableHead><TableHead className="text-right">Electricity per unit</TableHead><TableHead className="text-right">Expenses</TableHead><TableHead className="text-right">Sold</TableHead></TableRow></TableHeader>
            <TableBody>
              {d.rows.map((r) => (
                <TableRow key={r.date} data-testid="expense-row"><TableCell>{dayName(r.date)}</TableCell><TableCell className="text-right">{rupees(r.fixed_paise)}</TableCell><TableCell className="text-right">{rupees(r.unit_paise)}</TableCell><TableCell className="text-right font-medium">{rupees(r.total_paise)}</TableCell><TableCell className="text-right">{rupees(r.sales_paise)}</TableCell></TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent></Card>
      {!!d?.totals.items.length && <p className="mt-3 text-sm text-muted-foreground">{d.totals.items.map((i) => `${i.label} ${rupees(i.amount_paise)}`).join(" · ")}</p>}
    </>
  );
}
