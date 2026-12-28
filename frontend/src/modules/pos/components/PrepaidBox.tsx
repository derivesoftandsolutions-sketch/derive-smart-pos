"use client";
import { useState } from "react";
import { Gift, Wallet } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { usePos } from "@/store/pos.store";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type GiftCard, useGiftSettings, useLookupGiftCard } from "@/modules/giftcards/api";
import { useAuth } from "@/store/auth.store";

/** What the customer pays with before cash, UPI or card: store credit and/or a gift card. Both are optional and take part of the bill. */
export function PrepaidBox({ total, advance, hasCustomer, payIsWallet, walletUse, giftUse }: {
  total: number; advance: number; hasCustomer: boolean; payIsWallet: boolean; walletUse: number; giftUse: number;
}) {
  const { walletUse: walletText, giftCode, giftUse: giftText, setPrepaid } = usePos();
  const settings = useGiftSettings(useAuth((s) => s.can("pos.use")));
  const lookup = useLookupGiftCard();
  const [card, setCard] = useState<GiftCard | null>(null);
  const giftOn = !!settings.data?.enabled;
  const showWallet = hasCustomer && advance > 0 && !payIsWallet;
  if (!showWallet && !giftOn) return null;
  const room = (other: number) => Math.max(0, total - other);

  async function check() {
    try {
      const c = await lookup.mutateAsync(giftCode);
      setCard(c);
      setPrepaid({ giftBalance: c.state === "active" ? c.balance_paise : 0 });
      if (c.state !== "active") toast.error(c.state === "void" ? "This gift card has been cancelled." : c.state === "expired" ? "This gift card has ended." : "This gift card has nothing left.");
    } catch (e) { setCard(null); setPrepaid({ giftBalance: 0 }); toast.error(e instanceof Error ? e.message : "Gift card not found."); }
  }
  const walletMax = Math.min(advance, room(giftUse));
  const giftMax = card ? Math.min(card.balance_paise, room(walletUse)) : 0;
  return (
    <div className="space-y-2 rounded-xl border border-dashed p-2.5" data-testid="prepaid-box">
      <p className="text-xs uppercase tracking-wide text-muted-foreground">Pay a part with</p>
      {showWallet && (
        <div className="flex items-center gap-2" data-testid="part-wallet">
          <Wallet className="h-4 w-4 shrink-0 text-indigo-600" />
          <span className="whitespace-nowrap text-sm">Store credit {rupees(advance)}</span>
          <Input inputMode="decimal" className="h-8 min-w-0" placeholder="Use ₹" aria-label="Use store credit" value={walletText} onChange={(e) => setPrepaid({ walletUse: e.target.value })} />
          <Button type="button" variant="outline" size="sm" className="h-8" onClick={() => setPrepaid({ walletUse: String(walletMax / 100) })}>Max</Button>
        </div>
      )}
      {giftOn && (
        <div className="space-y-1.5" data-testid="part-gift">
          <div className="flex items-center gap-2">
            <Gift className="h-4 w-4 shrink-0 text-indigo-600" />
            <Input className="h-8 min-w-0 font-mono uppercase" placeholder="Gift card code" aria-label="Gift card code" value={giftCode} onChange={(e) => { setPrepaid({ giftCode: e.target.value, giftUse: "", giftBalance: 0 }); setCard(null); }} />
            <Button type="button" variant="outline" size="sm" className="h-8" disabled={!giftCode.trim() || lookup.isPending} onClick={check} data-testid="gift-check">Check</Button>
          </div>
          {card?.state === "active" && (
            <div className="flex items-center gap-2 pl-6 text-sm">
              <span className="whitespace-nowrap text-muted-foreground">Balance <b className="text-foreground" data-testid="gift-have">{rupees(card.balance_paise)}</b> · use</span>
              <Input inputMode="decimal" className="h-8 w-24" placeholder={`${giftMax / 100}`} aria-label="Gift card amount" value={giftText} onChange={(e) => setPrepaid({ giftUse: e.target.value })} />
              <span className="text-xs text-muted-foreground">empty = {rupees(giftMax)}</span>
            </div>
          )}
        </div>
      )}
      {(walletUse > 0 || giftUse > 0) && <p className="text-xs text-muted-foreground" data-testid="prepaid-sum">{walletUse > 0 && `Store credit ${rupees(walletUse)}`}{walletUse > 0 && giftUse > 0 && " + "}{giftUse > 0 && `Gift card ${rupees(giftUse)}`} · left to pay <b className="text-foreground">{rupees(room(walletUse + giftUse))}</b></p>}
    </div>
  );
}

/** A typed rupee amount in paise: 0 when empty, null when it is not an amount. */
export const amountPaise = (t: string): number | null => (t.trim() === "" ? 0 : toPaise(t));
