"use client";
import { useState } from "react";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { useCancelPurchase, usePurchase } from "../api";

/** One purchase with its lines; it can be cancelled with a written reason (the stock goes back out). */
export function PurchaseDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const q = usePurchase(id ?? undefined);
  const cancel = useCancelPurchase(id ?? "");
  const [reason, setReason] = useState("");
  const [asking, setAsking] = useState(false);
  const p = q.data;
  return (
    <Dialog open={!!id} onOpenChange={(o) => { if (!o) { setAsking(false); setReason(""); onClose(); } }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl" data-testid="purchase-dialog">
        <DialogHeader><DialogTitle>{p ? `${p.kind === "production" ? "Production" : "Purchase"} ${p.number}` : "Purchase"}</DialogTitle>
          <DialogDescription>{p ? `${p.date} · ${p.kind === "production" ? "Made in the shop" : p.supplier_name || "No supplier"}${p.bill_no ? ` · bill ${p.bill_no}` : ""}` : "Loading"}</DialogDescription></DialogHeader>
        {!p ? <Skeleton className="h-40 w-full" /> : (
          <div className="space-y-3">
            {p.status === "cancelled" && <div className="rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm"><Badge variant="destructive">Cancelled</Badge><p className="mt-1">{p.cancel_reason}</p></div>}
            <Table>
              <TableHeader><TableRow><TableHead>Product</TableHead><TableHead className="text-right">Qty</TableHead><TableHead className="text-right">{p.kind === "production" ? "Production cost each" : "Cost each"}</TableHead><TableHead className="text-right">Total</TableHead></TableRow></TableHeader>
              <TableBody>{p.lines?.map((l, i) => (
                <TableRow key={i}><TableCell className="whitespace-normal">{l.name}{!!l.tax_bp && <div className="text-xs text-muted-foreground">GST {l.tax_bp / 100}%{l.hsn && ` · HSN ${l.hsn}`} · {rupees(l.tax_paise ?? 0)}</div>}</TableCell><TableCell className="text-right">{l.qty} {l.unit}</TableCell>
                  <TableCell className="text-right">{rupees(l.cost_paise)}</TableCell><TableCell className="text-right">{rupees(l.total_paise)}</TableCell></TableRow>))}</TableBody>
            </Table>
            {p.kind === "production" ? <p className="text-sm">Production cost <b>{rupees(p.total_paise)}</b></p> : <p className="text-sm">Total <b>{rupees(p.total_paise)}</b>{!!p.tax_paise && <> (GST <b>{rupees(p.tax_paise)}</b>{p.supplier_gstin ? ` · supplier ${p.supplier_gstin}` : " · no supplier GSTIN: not claimable"})</>} · Paid <b>{rupees(p.paid_paise)}</b>{p.method && ` (${p.method})`} · Due <b>{rupees(p.due_paise)}</b></p>}
            <p className="text-xs text-muted-foreground">Entered by {p.created_by || "–"} · {when(p.created_at)}{p.note && ` · ${p.note}`}</p>
            {p.status === "active" && (asking ? (
              <form className="flex gap-2" onSubmit={async (e) => { e.preventDefault(); try { await cancel.mutateAsync(reason); setAsking(false); setReason(""); } catch { /* toast shown */ } }}>
                <Input aria-label="Cancel reason" placeholder="Why is it cancelled?" value={reason} maxLength={200} onChange={(e) => setReason(e.target.value)} autoFocus />
                <LoadingButton type="submit" variant="destructive" isLoading={cancel.isPending} disabled={reason.trim().length < 3}>Cancel purchase</LoadingButton>
              </form>
            ) : <button type="button" className="text-sm text-destructive underline" onClick={() => setAsking(true)} data-testid="cancel-purchase">Cancel this purchase</button>)}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
