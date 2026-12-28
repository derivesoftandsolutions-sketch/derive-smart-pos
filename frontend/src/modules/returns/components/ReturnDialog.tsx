"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { useCreateReturn, useLookup } from "../api";
import type { CreditNote, RefundMethod } from "../types";

type Pick = { qty: string; restock: boolean };
const milli = (s: string) => { const n = Number(s); return Number.isFinite(n) && n > 0 ? Math.round(n * 1000) : 0; };
/** The money of one line for `q` of `sold` units (the server rounds the same way, so a full return is exactly the line). */
const part = (total: number, q: number, sold: number) => (sold > 0 ? Math.floor((2 * total * q + sold) / (2 * sold)) : 0);

/** Take items of one bill back: choose the lines and quantities, say why, and pick how any money goes back. Makes a credit note. */
export function ReturnDialog({ number, onClose, onDone }: { number: string | null; onClose: () => void; onDone?: (note: CreditNote) => void }) {
  const look = useLookup(number ?? "");
  const make = useCreateReturn();
  const [picks, setPicks] = useState<Record<number, Pick>>({});
  const [reason, setReason] = useState("");
  const [method, setMethod] = useState<RefundMethod>("cash");
  const bill = look.data?.bill;
  useEffect(() => { setPicks({}); setReason(""); setMethod("cash"); }, [number]);

  const soldMilli = (l: { sold: string }) => milli(l.sold);
  const chosen = (bill?.lines ?? []).map((l) => ({ l, p: picks[l.line_id] })).filter((x) => x.p && milli(x.p.qty) > 0);
  const value = chosen.reduce((a, { l, p }) => a + part(l.line_total_paise, milli(p!.qty), soldMilli(l)), 0);
  const udhaar = bill ? Math.min(value, bill.credit_paise) : 0;   // an estimate: the server takes the udhaar part of the bill off first

  function set(id: number, patch: Partial<Pick>) { setPicks((s) => ({ ...s, [id]: { ...(s[id] ?? { qty: "", restock: true }), ...patch } })); }

  async function submit() {
    if (!bill) return;
    try {
      const r = await make.mutateAsync({ invoice_id: bill.invoice_id, reason, refund_method: method, items: chosen.map(({ l, p }) => ({ line_id: l.line_id, qty: p!.qty, restock: p!.restock })) });
      toast.success(`Credit note ${r.return.number} made`);
      onDone?.(r.return); onClose();
    } catch { /* the mutation already showed the message */ }
  }

  const notFound = look.error instanceof ApiError && look.error.status === 404;
  return (
    <Dialog open={!!number} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader><DialogTitle>Return items{bill ? ` · ${bill.number}` : ""}</DialogTitle>
          <DialogDescription>{bill ? `${when(bill.created_at)}${bill.customer_name ? ` · ${bill.customer_name}` : ""}` : "Finding the bill"}</DialogDescription></DialogHeader>
        {look.isLoading && <Skeleton className="h-40 w-full" />}
        {notFound && <p className="text-sm text-destructive" data-testid="return-notfound">There is no bill with that number.</p>}
        {bill && (
          <div className="space-y-4" data-testid="return-form">
            {!bill.can_return && <div className="rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm" data-testid="return-blocked"><Badge variant="destructive">No return</Badge> <span className="ml-2">{bill.blocked_reason}</span></div>}
            {!!look.data?.returns.length && <p className="text-xs text-muted-foreground">Earlier returns on this bill: {look.data.returns.map((r) => `${r.number} (${rupees(r.total_paise)})`).join(", ")}</p>}
            <Table>
              <TableHeader><TableRow><TableHead>Item</TableHead><TableHead className="text-right">Can return</TableHead><TableHead className="w-28">Bring back</TableHead><TableHead className="w-24 text-center">Resell</TableHead></TableRow></TableHeader>
              <TableBody>
                {bill.lines.map((l) => (
                  <TableRow key={l.line_id} data-testid="return-line">
                    <TableCell className="whitespace-normal">{l.name}<span className="block text-xs text-muted-foreground">{rupees(l.price_paise)} each · sold {l.sold} {l.unit}{l.returned !== "0" && `, returned ${l.returned}`}</span></TableCell>
                    <TableCell className="text-right">{l.left} {l.unit}</TableCell>
                    <TableCell><Input inputMode="decimal" aria-label={`Quantity of ${l.name} to return`} disabled={!bill.can_return || l.left_milli <= 0} value={picks[l.line_id]?.qty ?? ""} placeholder="0"
                      onChange={(e) => set(l.line_id, { qty: e.target.value })} />
                      <button type="button" className="mt-1 text-xs text-primary underline disabled:hidden" disabled={!bill.can_return || l.left_milli <= 0} onClick={() => set(l.line_id, { qty: l.left })}>All</button></TableCell>
                    <TableCell className="text-center"><Checkbox aria-label={`Put ${l.name} back on the shelf`} disabled={!bill.can_return || l.left_milli <= 0} checked={picks[l.line_id]?.restock ?? true} onCheckedChange={(c) => set(l.line_id, { restock: c === true })} /></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <p className="text-xs text-muted-foreground">Tick Resell when the item goes back on the shelf (stock goes up). Leave it clear for damaged goods.</p>
            {bill.can_return && (
              <div className="space-y-3">
                <Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why is it coming back?" maxLength={200} aria-label="Reason for the return" rows={2} />
                <div className="flex flex-wrap items-center gap-3">
                  <Select value={method} onValueChange={(v) => setMethod(v as RefundMethod)}>
                    <SelectTrigger className="w-44" aria-label="Refund by"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="cash">Refund in cash</SelectItem><SelectItem value="upi">Refund by UPI</SelectItem><SelectItem value="card">Refund to card</SelectItem>{bill.customer_id && <SelectItem value="credit">Add to store credit</SelectItem>}</SelectContent>
                  </Select>
                  <div className="ml-auto text-right text-sm" data-testid="return-total">
                    <p className="text-muted-foreground">Credit note (about)</p>
                    <p className="text-lg font-bold">{rupees(value)}</p>
                    {((bill.wallet_paise ?? 0) > 0 || (bill.gift_paise ?? 0) > 0) && <p className="text-xs text-muted-foreground" data-testid="prepaid-note">The part of this bill paid with {(bill.wallet_paise ?? 0) > 0 && "store credit"}{(bill.wallet_paise ?? 0) > 0 && (bill.gift_paise ?? 0) > 0 && " and "}{(bill.gift_paise ?? 0) > 0 && "a gift card"} goes back there; only the rest is paid out.</p>}
                    {udhaar > 0 && <p className="text-xs text-muted-foreground">Up to {rupees(udhaar)} is taken off what {bill.customer_name || "the customer"} owes; only the rest is paid out.</p>}
                  </div>
                </div>
                <div className="flex gap-2"><LoadingButton isLoading={make.isPending} disabled={!chosen.length || reason.trim().length < 3} onClick={submit} data-testid="make-return">Make credit note</LoadingButton><Button variant="outline" onClick={onClose}>Close</Button></div>
              </div>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
