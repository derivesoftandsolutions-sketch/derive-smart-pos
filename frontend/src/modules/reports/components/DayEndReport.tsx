"use client";
import { useState } from "react";
import { Download } from "lucide-react";
import { ApiError } from "@/lib/api";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useDayEnd } from "../api";

const PAY = [["cash", "Cash"], ["upi", "UPI"], ["card", "Card"], ["credit", "Udhaar"], ["wallet", "Store credit"], ["giftcard", "Gift card"]] as const;
const time = (s: string) => new Date(s).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });
const Line = ({ label, value, strong, id }: { label: string; value: string; strong?: boolean; id?: string }) => (
  <div className={`flex justify-between gap-3 py-1 text-sm ${strong ? "border-t pt-2 text-base font-bold" : ""}`}><span className={strong ? "" : "text-muted-foreground"}>{label}</span><span data-testid={id}>{value}</span></div>
);

/** The closing sheet for one day: sales by payment type, returns, expenses and every cash drawer's count. */
export function DayEndReport() {
  const [date, setDate] = useState(() => new Date().toLocaleDateString("en-CA"));
  const q = useDayEnd(date);
  const d = q.data;
  const locked = q.error instanceof ApiError && q.error.code === "FEATURE_LOCKED";
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Input type="date" aria-label="Day" className="w-44" value={date} max={new Date().toLocaleDateString("en-CA")} onChange={(e) => e.target.value && setDate(e.target.value)} />
        <Button variant="outline" size="sm" asChild><a href={`/api/reports/day-end.csv?date=${date}`} download data-testid="csv"><Download className="mr-2 h-4 w-4" />Download CSV</a></Button>
      </div>
      {locked && <p className="text-sm">Reports are not included in your plan.</p>}
      {q.isLoading && <Skeleton className="h-64 w-full max-w-3xl" />}
      {d && (
        <div className="grid gap-4 lg:grid-cols-2" data-testid="day-end">
          <Card>
            <CardHeader><CardTitle className="text-base">Sales</CardTitle></CardHeader>
            <CardContent>
              <Line label={`Bills${d.cancelled ? ` (${d.cancelled} cancelled, not counted)` : ""}`} value={String(d.bills)} id="de-bills" />
              {PAY.map(([k, label]) => <Line key={k} label={label} value={rupees(d.by_pay[k])} />)}
              <Line label="Total sales" value={rupees(d.sales_paise)} strong id="de-sales" />
              <Line label="GST in the sales" value={rupees(d.tax_paise)} />
              {!!d.returns?.count && <><Line label={`Returned (${d.returns.count} credit note${d.returns.count > 1 ? "s" : ""})`} value={`- ${rupees(d.returns.total_paise)}`} /><Line label="Sales after returns" value={rupees(d.net_sales_paise)} strong id="de-net" /></>}
              {d.expenses_paise != null && <Line label="Expenses" value={rupees(d.expenses_paise)} />}
              {d.profit_paise != null && <Line label="Profit after expenses" value={rupees(d.profit_paise)} strong />}
            </CardContent>
          </Card>
          {d.shifts && (
            <Card>
              <CardHeader><CardTitle className="text-base">Cash drawers</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {d.shifts.open > 0 && <p className="rounded-md border border-amber-500/40 bg-amber-500/10 p-2 text-sm" data-testid="de-open">{d.shifts.open} shift{d.shifts.open > 1 ? "s are" : " is"} still open. Close {d.shifts.open > 1 ? "them" : "it"} before you finish the day.</p>}
                {!d.shifts.rows.length ? <p className="text-sm text-muted-foreground">No shifts were opened on this day.</p> : (
                  <Table>
                    <TableHeader><TableRow><TableHead>Who</TableHead><TableHead className="text-right">Should be</TableHead><TableHead className="text-right">Counted</TableHead><TableHead>Result</TableHead></TableRow></TableHeader>
                    <TableBody>{d.shifts.rows.map((s) => (
                      <TableRow key={s.id} data-testid="de-shift">
                        <TableCell className="whitespace-normal">{s.user_name}<span className="block text-xs text-muted-foreground">{time(s.opened_at)}{s.closed_at ? ` – ${time(s.closed_at)}` : " – open"}</span></TableCell>
                        <TableCell className="text-right">{s.expected_paise != null ? rupees(s.expected_paise) : "—"}</TableCell>
                        <TableCell className="text-right">{s.counted_paise != null ? rupees(s.counted_paise) : "—"}</TableCell>
                        <TableCell>{s.status === "open" ? <Badge variant="outline">Open</Badge> : s.verdict === "exact" ? <Badge>Exact</Badge> : <Badge variant="destructive">{s.verdict === "short" ? `Short ${rupees(-(s.difference_paise ?? 0))}` : `Extra ${rupees(s.difference_paise ?? 0)}`}</Badge>}</TableCell>
                      </TableRow>))}</TableBody>
                  </Table>
                )}
                {d.shifts.short_paise > 0 && <Line label="Total short" value={rupees(d.shifts.short_paise)} />}
                {d.shifts.extra_paise > 0 && <Line label="Total extra" value={rupees(d.shifts.extra_paise)} />}
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
