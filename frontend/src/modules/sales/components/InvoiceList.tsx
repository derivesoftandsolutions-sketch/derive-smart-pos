"use client";
import { useState } from "react";
import { Search, X } from "lucide-react";
import { useDebounced } from "@/hooks/useDebounced";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/shared/PageHeader";
import { INVOICE_PAGE, useInvoices } from "../api";
import { InvoiceDialog, PAY_LABEL, when } from "./InvoiceDialog";

const today = () => new Date().toLocaleDateString("en-CA"); // yyyy-mm-dd in the shop's own time
const ALL = "all";

/** Saved bills: today by default. Click a bill to see it, and to cancel it where allowed. */
export function InvoiceList() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [from, setFrom] = useState(today());
  const [to, setTo] = useState(today());
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const term = useDebounced(q.trim(), 250);
  const list = useInvoices({ q: term, status, from: term ? "" : from, to: term ? "" : to, offset });   // a search looks through every day
  const total = list.data?.total ?? 0;
  const sum = list.data?.invoices.reduce((a, i) => a + (i.status === "active" ? i.total_paise : 0), 0) ?? 0;
  const reset = (fn: () => void) => { fn(); setOffset(0); };

  return (
    <>
      <PageHeader title="Invoices" description="Every saved bill. A wrong bill is cancelled, never deleted." />
      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div className="relative w-full sm:w-80">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input className="pl-9 pr-9" placeholder="Search bill no., customer name, mobile or email" aria-label="Search bills" value={q} onChange={(e) => reset(() => setQ(e.target.value))} />
          {q && <Button size="icon" variant="ghost" className="absolute right-1 top-1/2 h-7 w-7 -translate-y-1/2" aria-label="Clear search" onClick={() => reset(() => setQ(""))}><X className="h-4 w-4" /></Button>}
        </div>
        <Input type="date" className="w-40" aria-label="From date" value={from} onChange={(e) => reset(() => setFrom(e.target.value))} />
        <Input type="date" className="w-40" aria-label="To date" value={to} onChange={(e) => reset(() => setTo(e.target.value))} />
        <Select value={status || ALL} onValueChange={(v) => reset(() => setStatus(v === ALL ? "" : v))}>
          <SelectTrigger className="w-40" aria-label="Status filter"><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value={ALL}>All bills</SelectItem><SelectItem value="active">Active</SelectItem><SelectItem value="cancelled">Cancelled</SelectItem></SelectContent>
        </Select>
        <Button variant="ghost" onClick={() => reset(() => { setFrom(""); setTo(""); })}>All dates</Button>
        {term && <p className="w-full text-xs text-muted-foreground" data-testid="search-all-dates">Searching every date for “{term}”.</p>}
      </div>
      <Card><CardContent className="p-0">
        <Table>
          <TableHeader><TableRow><TableHead>Bill</TableHead><TableHead>When</TableHead><TableHead>Customer</TableHead><TableHead>Cashier</TableHead><TableHead>Payment</TableHead><TableHead className="text-right">Total</TableHead><TableHead>Status</TableHead></TableRow></TableHeader>
          <TableBody>
            {list.isLoading && <TableRow><TableCell colSpan={7}><Skeleton className="h-6 w-full" /></TableCell></TableRow>}
            {list.data?.invoices.map((i) => (
              <TableRow key={i.id} className={`cursor-pointer ${i.status === "cancelled" ? "opacity-60" : ""}`} onClick={() => setOpen(i.id)} data-testid="invoice-row">
                <TableCell className="font-medium">{i.number}</TableCell><TableCell className="whitespace-nowrap">{when(i.created_at)}</TableCell>
                <TableCell className="whitespace-normal">{i.customer_name ? <>{i.customer_name}<span className="block text-xs text-muted-foreground">{[i.customer_phone, i.customer_email].filter(Boolean).join(" · ")}</span></> : <span className="text-muted-foreground">–</span>}</TableCell>
                <TableCell>{i.cashier_name}</TableCell><TableCell>{PAY_LABEL[i.pay_method]}</TableCell>
                <TableCell className="text-right">{rupees(i.total_paise)}</TableCell>
                <TableCell>{i.status === "cancelled" ? <Badge variant="destructive">Cancelled</Badge> : <Badge variant="secondary">Active</Badge>}</TableCell>
              </TableRow>
            ))}
            {!list.isLoading && total === 0 && <TableRow><TableCell colSpan={7} className="py-8 text-center text-muted-foreground">No bills found.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent></Card>
      <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground">
        <span>{total} bill{total === 1 ? "" : "s"}{total <= INVOICE_PAGE && total > 0 ? ` · ${rupees(sum)} sold (active bills)` : ""}</span>
        {total > INVOICE_PAGE && (
          <div className="flex items-center gap-2">
            <span>{offset + 1} to {Math.min(offset + INVOICE_PAGE, total)}</span>
            <Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - INVOICE_PAGE))}>Previous</Button>
            <Button variant="outline" size="sm" disabled={offset + INVOICE_PAGE >= total} onClick={() => setOffset(offset + INVOICE_PAGE)}>Next</Button>
          </div>
        )}
      </div>
      <InvoiceDialog id={open} onClose={() => setOpen(null)} />
    </>
  );
}
