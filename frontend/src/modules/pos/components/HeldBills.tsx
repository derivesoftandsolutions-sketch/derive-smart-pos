"use client";
import { useEffect, useState } from "react";
import { PauseCircle, PlayCircle } from "lucide-react";
import { toast } from "sonner";
import { rupees } from "@/lib/utils";
import { useHeld } from "@/store/held.store";
import { usePos } from "@/store/pos.store";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const sum = (lines: { product: { price_paise: number }; qtyMilli: number }[]) => lines.reduce((a, l) => a + Math.round((l.product.price_paise * l.qtyMilli) / 1000), 0);
const ago = (t: number) => { const m = Math.round((Date.now() - t) / 60000); return m < 1 ? "just now" : m < 60 ? `${m} min ago` : `${Math.round(m / 60)} h ago`; };

/** Put the bill on the shelf to serve the next customer, and bring it back later. */
export function HeldBills() {
  const { bills, init, hold, take } = useHeld();
  const pos = usePos();
  const [open, setOpen] = useState(false);
  useEffect(() => { init(); }, [init]);
  const snap = () => ({ lines: pos.lines, discountMode: pos.discountMode, discountText: pos.discountText, pay: pos.pay, cashGiven: pos.cashGiven, customer: pos.customer, paidNow: pos.paidNow, coupon: pos.coupon, redeemPoints: pos.redeemPoints, walletUse: pos.walletUse, giftCode: pos.giftCode, giftUse: pos.giftUse });
  const empty = pos.lines.length === 0;

  function holdNow() {
    if (!hold(snap())) { toast.error("You already have 20 bills on hold. Finish or discard one first."); return; }
    pos.newBill(); toast.success("Bill put on hold");
  }
  function resume(id: string) {
    if (!empty && !hold(snap())) { toast.error("20 bills are on hold. Finish or discard one first."); return; }
    const b = take(id);
    if (!b) return;
    pos.load(b.snap); setOpen(false);
    toast.success(empty ? "Bill is back" : "Your earlier bill was put on hold and this one is back");
  }
  return (
    <>
      <div className="flex gap-2">
        <Button variant="outline" size="sm" className="h-9 flex-1" disabled={empty} onClick={holdNow} data-testid="hold-bill"><PauseCircle className="mr-2 h-4 w-4" />Hold bill</Button>
        <Button variant="outline" size="sm" className="h-9 flex-1" disabled={!bills.length} onClick={() => setOpen(true)} data-testid="held-bills"><PlayCircle className="mr-2 h-4 w-4" />On hold ({bills.length})</Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-md">
          <DialogHeader><DialogTitle>Bills on hold</DialogTitle><DialogDescription>Kept on this device. Tap Resume to bring one back.</DialogDescription></DialogHeader>
          <ul className="space-y-2">
            {bills.map((b) => (
              <li key={b.id} className="flex items-center gap-3 rounded-lg border p-3" data-testid="held-row">
                <div className="min-w-0 flex-1"><p className="truncate font-medium">{b.label}</p><p className="text-xs text-muted-foreground">{b.items} item{b.items === 1 ? "" : "s"} · about {rupees(sum(b.snap.lines))} · {ago(b.at)}</p></div>
                <Button size="sm" onClick={() => resume(b.id)} data-testid="resume-bill">Resume</Button>
                <Button size="sm" variant="ghost" onClick={() => { take(b.id); toast.success("Held bill discarded"); }}>Discard</Button>
              </li>
            ))}
            {!bills.length && <li className="py-6 text-center text-sm text-muted-foreground">Nothing on hold.</li>}
          </ul>
        </DialogContent>
      </Dialog>
    </>
  );
}
