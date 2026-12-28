"use client";
import { useState } from "react";
import { Undo2 } from "lucide-react";
import { useDebounced } from "@/hooks/useDebounced";
import { rupees } from "@/lib/utils";
import { useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/shared/PageHeader";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { useReturns } from "../api";
import { CreditNoteDialog } from "./CreditNoteDialog";
import { ReturnDialog } from "./ReturnDialog";

/** Credit notes, newest first, and the place to start a return: type the bill number. */
export function ReturnsList() {
  const canReturn = useAuth((s) => s.can("bills.cancel"));
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [bill, setBill] = useState("");
  const [asking, setAsking] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const list = useReturns(useDebounced(q.trim(), 250), offset);
  const total = list.data?.total ?? 0;
  return (
    <>
      <PageHeader title="Returns" description="Items that came back. Each return makes a credit note; stock and the customer's account follow." />
      {canReturn && (
        <form className="mb-4 flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); if (bill.trim()) setAsking(bill.trim()); }}>
          <Input className="w-64" placeholder="Bill number, e.g. RS00012" aria-label="Bill number to return from" value={bill} onChange={(e) => setBill(e.target.value)} data-testid="return-bill-number" />
          <Button type="submit" disabled={!bill.trim()} data-testid="start-return"><Undo2 className="mr-2 h-4 w-4" />Find bill</Button>
        </form>
      )}
      <div className="mb-4"><Input className="w-64" placeholder="Search credit notes" aria-label="Search credit notes" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} /></div>
      <Card><CardContent className="p-0">
        <Table>
          <TableHeader><TableRow><TableHead>Credit note</TableHead><TableHead>Bill</TableHead><TableHead>When</TableHead><TableHead>Customer</TableHead><TableHead className="text-right">Value</TableHead><TableHead className="text-right">Paid back</TableHead></TableRow></TableHeader>
          <TableBody>
            {list.isLoading && <TableRow><TableCell colSpan={6}><Skeleton className="h-6 w-full" /></TableCell></TableRow>}
            {list.data?.returns.map((r) => (
              <TableRow key={r.id} className="cursor-pointer" onClick={() => setOpen(r.id)} data-testid="return-row">
                <TableCell className="font-medium">{r.number}</TableCell><TableCell>{r.invoice_number}</TableCell><TableCell>{when(r.created_at)}</TableCell><TableCell>{r.customer_name || "—"}</TableCell>
                <TableCell className="text-right">{rupees(r.total_paise)}</TableCell><TableCell className="text-right">{r.refund_paise ? rupees(r.refund_paise) : r.dues_paise ? "Off udhaar" : r.wallet_back_paise || r.gift_back_paise ? "To credit / card" : "—"}</TableCell>
              </TableRow>
            ))}
            {list.data && !list.data.returns.length && <TableRow><TableCell colSpan={6} className="py-8 text-center text-muted-foreground">No returns yet.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent></Card>
      {total > 25 && <div className="mt-3 flex items-center justify-end gap-2 text-sm"><Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 25))}>Previous</Button><Button variant="outline" size="sm" disabled={offset + 25 >= total} onClick={() => setOffset(offset + 25)}>Next</Button></div>}
      <ReturnDialog number={asking} onClose={() => setAsking(null)} onDone={(n) => { setBill(""); setOpen(n.id); }} />
      <CreditNoteDialog id={open} onClose={() => setOpen(null)} />
    </>
  );
}
