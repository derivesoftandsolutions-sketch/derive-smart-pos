"use client";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { useCreditNote } from "../api";

const HOW = { cash: "cash", upi: "UPI", card: "card", credit: "store credit" } as const;

/** One credit note, as it was made. */
export function CreditNoteDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const q = useCreditNote(id ?? undefined);
  const n = q.data;
  return (
    <Dialog open={!!id} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader><DialogTitle>{n ? `Credit note ${n.number}` : "Credit note"}</DialogTitle><DialogDescription>{n ? `${when(n.created_at)} · for bill ${n.invoice_number} · ${n.actor_name}` : "Loading"}</DialogDescription></DialogHeader>
        {!n ? <Skeleton className="h-40 w-full" /> : (
          <div className="space-y-4" data-testid="credit-note">
            <p className="text-sm"><span className="text-muted-foreground">Reason: </span>{n.reason}</p>
            <Table>
              <TableHeader><TableRow><TableHead>Item</TableHead><TableHead className="text-right">Qty</TableHead><TableHead className="text-right">Amount</TableHead></TableRow></TableHeader>
              <TableBody>{n.lines?.map((l, i) => (
                <TableRow key={i}><TableCell className="whitespace-normal">{l.name}{!l.restocked && <Badge variant="outline" className="ml-2">Damaged</Badge>}</TableCell><TableCell className="text-right">{l.qty} {l.unit}</TableCell><TableCell className="text-right">{rupees(l.total_paise)}</TableCell></TableRow>
              ))}</TableBody>
            </Table>
            <div className="ml-auto max-w-xs space-y-1 text-sm">
              {n.tax_paise > 0 && <div className="flex justify-between"><span className="text-muted-foreground">GST taken back</span><span>{rupees(n.tax_paise)}</span></div>}
              <div className="flex justify-between border-t pt-1 text-base font-bold"><span>Credit note</span><span>{rupees(n.total_paise)}</span></div>
              {n.dues_paise > 0 && <div className="flex justify-between"><span className="text-muted-foreground">Off what {n.customer_name || "the customer"} owes</span><span>{rupees(n.dues_paise)}</span></div>}
              {!!n.wallet_back_paise && <div className="flex justify-between" data-testid="note-wallet-back"><span className="text-muted-foreground">Back to store credit</span><span>{rupees(n.wallet_back_paise)}</span></div>}
              {!!n.gift_back_paise && <div className="flex justify-between" data-testid="note-gift-back"><span className="text-muted-foreground">Back on the gift card</span><span>{rupees(n.gift_back_paise)}</span></div>}
              {n.refund_paise > 0 && n.refund_method && <div className="flex justify-between"><span className="text-muted-foreground">Paid back by {HOW[n.refund_method]}</span><span>{rupees(n.refund_paise)}</span></div>}
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
