"use client";
import { useState } from "react";
import { Gift, Printer } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { usePrintSlip } from "@/modules/printing/api";
import { useAuth } from "@/store/auth.store";
import { type GiftCard, useSellGiftCard } from "../api";
import { giftCardSlip } from "../slip";

const METHODS = [["cash", "Cash"], ["upi", "UPI"], ["card", "Card"]] as const;
const dateText = (iso: string | null) => (iso ? new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "never ends");

/** Sell a gift card at the till: the amount, how it was paid, and (optionally) who bought it. The card code is shown, and can be printed. */
export function SellGiftCardDialog({ open, onClose, shop }: { open: boolean; onClose: () => void; shop: string }) {
  const sell = useSellGiftCard();
  const print = usePrintSlip();
  const canPrint = useAuth((s) => s.can("printing.print"));
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("cash");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [made, setMade] = useState<GiftCard | null>(null);
  function close() { setMade(null); setAmount(""); setName(""); setPhone(""); setMethod("cash"); onClose(); }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const p = toPaise(amount);
    if (p === null || p < 100) return void toast.error("The card value: an amount in rupees like 1000.");
    try { setMade((await sell.mutateAsync({ amount_paise: p, method, buyer_name: name, buyer_phone: phone })).card); } catch { /* the error toast was shown by the hook */ }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && close()}>
      <DialogContent className="sm:max-w-md" data-testid="sell-gift-dialog">
        <DialogHeader><DialogTitle>Sell a gift card</DialogTitle><DialogDescription>The money is taken now. The card can be spent on any later bill until it ends.</DialogDescription></DialogHeader>
        {made ? (
          <div className="space-y-4 text-center">
            <Gift className="mx-auto h-10 w-10 text-indigo-600" />
            <p className="text-sm text-muted-foreground">Give the customer this code</p>
            <p className="font-mono text-3xl font-bold tracking-widest" data-testid="gift-code">{made.show_code}</p>
            <p className="text-lg font-semibold">{rupees(made.balance_paise)}</p>
            <p className="text-sm text-muted-foreground">Valid until {dateText(made.expires_on)}</p>
            <div className="flex gap-2">
              {canPrint && <Button variant="outline" className="flex-1" onClick={() => print.mutate(giftCardSlip(made, shop))}><Printer className="mr-2 h-4 w-4" />Print card slip</Button>}
              <Button className="flex-1" onClick={close} data-testid="gift-done">Done</Button>
            </div>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <div className="space-y-2"><Label htmlFor="gamount">Card value (₹)</Label><Input id="gamount" inputMode="decimal" autoFocus value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="1000" /></div>
            <div className="space-y-2"><Label>Paid by</Label>
              <div className="grid grid-cols-3 gap-2" role="group" aria-label="Paid by">{METHODS.map(([id, label]) => (
                <Button key={id} type="button" variant={method === id ? "default" : "outline"} aria-pressed={method === id} onClick={() => setMethod(id)}>{label}</Button>))}</div></div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2"><Label htmlFor="gname">Buyer's name (optional)</Label><Input id="gname" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} /></div>
              <div className="space-y-2"><Label htmlFor="gphone">Mobile (optional)</Label><Input id="gphone" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
            </div>
            <LoadingButton type="submit" className="w-full" isLoading={sell.isPending}>Sell card</LoadingButton>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
