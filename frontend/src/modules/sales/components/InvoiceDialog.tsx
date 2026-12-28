"use client";
import { useState } from "react";
import { FileText, Undo2 } from "lucide-react";
import { toast } from "sonner";
import { giftSentence } from "@/lib/giftText";
import { pointsSentence, typedDiscountPaise } from "../billText";
import { rupees } from "@/lib/utils";
import { useAuth } from "@/store/auth.store";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { printA4Invoice } from "@/lib/a4Invoice";
import { SendBillButton } from "@/modules/messaging/components/SendBillButton";
import { PrintReceiptButton } from "@/modules/printing/components/PrintReceiptButton";
import { ReturnDialog } from "@/modules/returns/components/ReturnDialog";
import { useCancelInvoice, useInvoice } from "../api";

export const when = (iso: string) => new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });
export const PAY_LABEL = { cash: "Cash", upi: "UPI", card: "Card", credit: "Udhaar", wallet: "Store credit", giftcard: "Gift card" } as const;

/** One bill, as it was on the day: shop details, lines, totals. A bill can be cancelled here, with a reason. */
export function InvoiceDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const inv = useInvoice(id ?? undefined);
  const cancel = useCancelInvoice();
  const canCancel = useAuth((s) => s.can("bills.cancel"));
  const [asking, setAsking] = useState(false);
  const [returning, setReturning] = useState(false);
  const [reason, setReason] = useState("");
  const i = inv.data;

  async function doCancel() {
    if (!id) return;
    try { await cancel.mutateAsync({ id, reason }); } catch { return; }
    toast.success("Bill cancelled. Stock is back.");
    setAsking(false); setReason("");
  }

  return (
    <Dialog open={!!id} onOpenChange={(o) => { if (!o) { setAsking(false); setReason(""); onClose(); } }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader><DialogTitle>{i ? `Bill ${i.number}` : "Bill"}</DialogTitle><DialogDescription>{i ? `${when(i.created_at)} · ${i.cashier_name}` : "Loading"}</DialogDescription></DialogHeader>
        {!i ? <Skeleton className="h-48 w-full" /> : (
          <div className="space-y-4" data-testid="invoice-detail">
            {i.status === "cancelled" && (
              <div className="rounded-lg border border-destructive/40 bg-destructive/5 p-3 text-sm"><Badge variant="destructive">Cancelled</Badge>
                <p className="mt-1">{i.cancel_reason}</p><p className="text-xs text-muted-foreground">{i.cancelled_by} · {i.cancelled_at && when(i.cancelled_at)}</p></div>
            )}
            <div className="text-center text-sm">
              <p className="text-base font-semibold">{i.shop.name || "Shop"}</p>
              {i.shop.address && <p className="whitespace-pre-line">{i.shop.address}</p>}
              {i.shop.place && <p>{i.shop.place}</p>}
              <p className="text-muted-foreground">{[i.shop.phone && `Ph ${i.shop.phone}`, i.shop.gstin && `GSTIN ${i.shop.gstin}`].filter(Boolean).join(" · ")}</p>
            </div>
            <Table>
              <TableHeader><TableRow><TableHead>Item</TableHead><TableHead className="text-right">Qty</TableHead><TableHead className="text-right">Rate</TableHead><TableHead className="text-right">Amount</TableHead></TableRow></TableHeader>
              <TableBody>
                {i.lines?.map((l, n) => (
                  <TableRow key={n}>
                    <TableCell className="whitespace-normal">{l.name}{l.tax_bp > 0 && <span className="text-xs text-muted-foreground"> · GST {l.tax_bp / 100}%</span>}</TableCell>
                    <TableCell className="text-right">{l.qty} {l.unit}</TableCell><TableCell className="text-right">{rupees(l.price_paise)}</TableCell><TableCell className="text-right">{rupees(l.gross_paise)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            {pointsSentence(i) && <div className="rounded-md bg-amber-500/10 p-2 text-center text-sm font-medium" data-testid="inv-points">⭐ {pointsSentence(i)}</div>}
            {(i.gifts ?? []).map((g) => <div key={g.id} className="rounded-md border-2 border-dashed p-2 text-center text-sm font-semibold" data-testid="inv-gift">🎁 {giftSentence(g)}</div>)}
            <div className="ml-auto max-w-xs space-y-1 text-sm">
              <div className="flex justify-between"><span className="text-muted-foreground">Subtotal</span><span>{rupees(i.subtotal_paise)}</span></div>
              {i.offers.map((o) => <div key={o.id} className="flex justify-between" data-testid="inv-offer"><span className="text-muted-foreground">Offer: {o.name}</span><span>- {rupees(o.amount_paise)}</span></div>)}
              
              {!!i.loyalty?.redeemed && <div className="flex justify-between" data-testid="inv-points-used"><span className="text-muted-foreground">Points used ({i.loyalty.redeemed})</span><span>- {rupees(i.loyalty.discount_paise ?? 0)}</span></div>}
              {i.coupon_code && <div className="flex justify-between" data-testid="inv-coupon"><span className="text-muted-foreground">Coupon {i.coupon_code}</span><span>- {rupees(typedDiscountPaise(i))}</span></div>}
              {!i.coupon_code && typedDiscountPaise(i) > 0 && <div className="flex justify-between"><span className="text-muted-foreground">Discount</span><span>- {rupees(typedDiscountPaise(i))}</span></div>}
              {i.tax_paise > 0 && <div className="flex justify-between"><span className="text-muted-foreground">GST</span><span>{rupees(i.tax_paise)}</span></div>}
              <div className="flex justify-between border-t pt-1 text-base font-bold"><span>Total</span><span>{rupees(i.total_paise)}</span></div>
              {!!i.wallet_paise && i.pay_method !== "wallet" && <div className="flex justify-between text-muted-foreground" data-testid="inv-wallet"><span>Paid from store credit</span><span>{rupees(i.wallet_paise)}</span></div>}
              {!!i.gift_paise && i.pay_method !== "giftcard" && <div className="flex justify-between text-muted-foreground" data-testid="inv-gift"><span>Paid with gift card {i.gift_code}</span><span>{rupees(i.gift_paise)}</span></div>}
              <div className="flex justify-between text-muted-foreground"><span>Paid by {PAY_LABEL[i.pay_method]}</span><span>{i.change_paise !== null && i.change_paise !== undefined ? `change ${rupees(i.change_paise)}` : ""}</span></div>
              {i.pay_method === "credit" && (
                <div className="space-y-1 rounded-md bg-muted/60 p-2" data-testid="udhaar-lines">
                  {i.customer_name && <div className="flex justify-between"><span className="text-muted-foreground">Customer</span><span>{i.customer_name}{i.customer_phone && ` · ${i.customer_phone}`}{i.customer_email && ` · ${i.customer_email}`}</span></div>}
                  {i.customer_gstin && <div className="flex justify-between" data-testid="inv-buyer-gstin"><span className="text-muted-foreground">Buyer GSTIN</span><span className="font-mono">{i.customer_gstin}</span></div>}
                  {i.paid_paise > 0 && <div className="flex justify-between"><span className="text-muted-foreground">Paid now</span><span>{rupees(i.paid_paise)}</span></div>}
                  <div className="flex justify-between font-semibold"><span>On udhaar</span><span>{rupees(i.credit_paise)}</span></div>
                </div>
              )}
              {i.profit_paise !== undefined && (
                <div className="flex justify-between border-t pt-1" data-testid="profit"><span className="text-muted-foreground">Profit (before GST)</span><span className={i.profit_paise < 0 ? "text-destructive" : "font-medium text-emerald-600"}>{rupees(i.profit_paise)}</span></div>
              )}
              {!!i.profit_unknown_lines && <p className="text-xs text-muted-foreground">{i.profit_unknown_lines} item{i.profit_unknown_lines > 1 ? "s" : ""} had no purchase price and are left out of the profit.</p>}
            </div>
            <div className="flex flex-wrap gap-2" data-testid="invoice-actions">
              <PrintReceiptButton id={i.id} />
              <Button variant="outline" onClick={() => printA4Invoice(i)} data-testid="print-a4"><FileText className="mr-2 h-4 w-4" />Print A4 / PDF</Button>
              {i.status === "active" && canCancel && <Button variant="outline" onClick={() => setReturning(true)} data-testid="return-items"><Undo2 className="mr-2 h-4 w-4" />Return items…</Button>}
              {i.status === "active" && canCancel && !asking && <Button variant="outline" className="text-destructive" onClick={() => setAsking(true)} data-testid="cancel-bill">Cancel bill…</Button>}
            </div>
            {i.status === "active" && <SendBillButton invoiceId={i.id} phone={i.customer_phone} />}
            {i.status === "active" && canCancel && asking && (
              <div className="space-y-2 rounded-lg border p-3">
                <Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why is this bill cancelled?" maxLength={200} aria-label="Reason for cancelling" rows={2} />
                <div className="flex gap-2"><LoadingButton variant="destructive" isLoading={cancel.isPending} disabled={reason.trim().length < 3} onClick={doCancel}>Cancel this bill</LoadingButton><Button variant="outline" onClick={() => setAsking(false)}>Keep it</Button></div>
              </div>
            )}
          </div>
        )}
      </DialogContent>
      <ReturnDialog number={returning && i ? i.number : null} onClose={() => setReturning(false)} />
    </Dialog>
  );
}
