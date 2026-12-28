"use client";
import { useEffect, useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Banknote, BadgeCheck, CreditCard, HandCoins, Percent, ReceiptIndianRupee, Smartphone, TicketPercent, Trash2, UserRound, Wallet } from "lucide-react";
import { toast } from "sonner";
import { earnedPoints, maxRedeemable } from "@/lib/loyalty";
import { LoyaltyBox } from "@/modules/loyalty/components/LoyaltyBox";
import { useLoyaltySettings, usePoints } from "@/modules/loyalty/api";
import { NeedShiftNotice } from "@/modules/shifts/components/NeedShiftNotice";
import { billTotals, discountPaise, formatQtyMilli } from "@/lib/billing";
import { toPaise } from "@/lib/pricing";
import { cn, rupees } from "@/lib/utils";
import { publishThanks } from "@/modules/customer-display/channel";
import { useDisplayFeed } from "@/modules/customer-display/useDisplayFeed";
import { usePos, type PayMethod } from "@/store/pos.store";
import { useAuth } from "@/store/auth.store";
import { AccordionItem } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { QrCode } from "@/components/shared/qr/QrCode";
import { isLocked, useCustomers } from "@/modules/customers/api";
import { CustomerPicker } from "@/modules/customers/components/CustomerPicker";
import { useOfferSettings } from "@/modules/offers/api";
import { useCreateInvoice } from "@/modules/sales/api";
import type { Invoice } from "@/modules/sales/types";
import { useStore } from "@/modules/store/api";
import { usePrintReceipt, usePrintSettings } from "@/modules/printing/api";
import { useBillPreview } from "../useBillPreview";
import { GiftNotice } from "./GiftNotice";
import { BillSavedDialog } from "./BillSavedDialog";
import { HeldBills } from "./HeldBills";
import { PrepaidBox, amountPaise } from "./PrepaidBox";

const METHODS: { id: PayMethod; label: string; icon: typeof Banknote }[] = [
  { id: "cash", label: "Cash", icon: Banknote }, { id: "upi", label: "UPI", icon: Smartphone }, { id: "card", label: "Card", icon: CreditCard }, { id: "credit", label: "Udhaar", icon: HandCoins }, { id: "wallet", label: "Credit", icon: Wallet },
];

/** Totals, discount and payment. */
export function BillPanel() {
  const { lines, discountMode, discountText, pay, cashGiven, customer, paidNow, coupon, redeemPoints, walletUse: walletText, giftCode, giftUse: giftText, giftBalance, setRedeemPoints, setDiscount, setPay, setCash, setCustomer, setPaidNow, setCoupon, newBill } = usePos();
  const canDiscount = useAuth((s) => s.can("discounts.apply"));
  const store = useStore();
  const create = useCreateInvoice();
  const qc = useQueryClient();
  const [saved, setSaved] = useState<Invoice | null>(null);
  const printSettings = usePrintSettings();
  const autoPrint = usePrintReceipt(true);

  const preview = useBillPreview();
  const limits = useOfferSettings();
  const limitBp = canDiscount ? 10000 : limits.data?.cashier_max_bp ?? 0;       // the owner and managers have no limit; a cashier has the shop's limit (0 = none)
  const mayType = canDiscount || limitBp > 0;
  const [codeText, setCodeText] = useState("");
  const typed = !preview.coupon && mayType;                                       // a coupon replaces a typed discount: only one per bill

  const loyaltyQ = useLoyaltySettings(useAuth((s) => s.can("customers.use")));
  const ls = loyaltyQ.data;
  const loyalty = useMemo(() => ({ on: !!ls?.enabled, value: ls?.point_value_paise ?? 100, maxBp: ls?.max_redeem_bp ?? 5000, min: ls?.min_redeem ?? 0, per100: ls?.earn_per_100 ?? 0 }), [ls]);
  const points = usePoints(customer?.id, loyalty.on);
  const totals = useMemo(() => {
    const base = lines.map((l) => ({ priceP: l.product.price_paise, qtyMilli: l.qtyMilli, taxBp: l.product.gst_rate_bp, inclusive: l.product.tax_inclusive }));
    const offers = lines.map((l) => preview.byProduct[l.product.id] ?? 0);
    const left = billTotals(base, 0, offers).subtotal - offers.reduce((a, b) => a + b, 0);   // what is left to discount after the offers
    const other = preview.coupon ? preview.coupon.discount_paise : typed ? discountPaise(discountMode, discountText, left) : 0;
    const pts = loyalty.on && customer ? Math.min(Number(redeemPoints) || 0, maxRedeemable(points.data?.balance ?? 0, left - Math.min(other, left), loyalty.value, loyalty.maxBp, loyalty.min)) : 0;
    const pointsPaise = pts * loyalty.value;
    return { ...billTotals(base, other + pointsPaise, offers), left, offers: offers.reduce((a, b) => a + b, 0), pointsUsed: pts, pointsPaise, otherDiscount: other };
  }, [lines, discountMode, discountText, typed, preview.byProduct, preview.coupon, redeemPoints, customer, points.data, loyalty]);
  useDisplayFeed(totals.total, totals.discount);
  const typedOver = typed && !canDiscount && discountText.trim() !== "" && discountPaise(discountMode, discountText, totals.left) > Math.round((totals.left * limitBp) / 10000);

  const canCredit = useAuth((s) => s.can("customers.use"));
  const plan = useCustomers({ q: "", due: false, limit: 1 }, canCredit);                // only to learn whether the plan has udhaar
  const creditOff = !canCredit || isLocked(plan.error);          // the same switch decides whether a customer can be put on a bill at all
  const [custOpen, setCustOpen] = useState(false);
  const [discOpen, setDiscOpen] = useState(false);
  useEffect(() => { if ((pay === "credit" || pay === "wallet") && !customer) setCustOpen(true); }, [pay, customer]);   // udhaar needs a customer: open the box for the cashier
  useEffect(() => { if (customer) setCustOpen(false); }, [customer]);                              // chosen: fold it away, the bar shows the name
  const advance = customer ? Math.max(0, -customer.balance_paise) : 0;                      // store credit = what the customer has paid in advance
  const typedGift = amountPaise(giftText) ?? 0;
  const giftPaise = giftCode.trim() && giftBalance > 0 ? Math.min(giftBalance, typedGift > 0 ? typedGift : giftBalance, totals.total) : 0;      // a part paid with a gift card
  const walletPaise = !customer ? 0 : pay === "wallet" ? Math.max(0, totals.total - giftPaise) : Math.min(amountPaise(walletText) ?? 0, advance, totals.total - giftPaise);   // a part paid from store credit
  const due = totals.total - walletPaise - giftPaise;                                      // what is left for cash, UPI, card or udhaar
  const given = toPaise(cashGiven);
  const paidP = paidNow.trim() === "" ? 0 : toPaise(paidNow);
  const credit = paidP === null ? null : due - paidP;                                       // what goes on the customer's account
  const overLimit = !!customer && customer.credit_limit_paise > 0 && credit !== null && customer.balance_paise + credit > customer.credit_limit_paise;
  const creditBlock = pay !== "credit" ? "" : !customer ? "Choose the customer." : credit === null ? "Check the amount paid now." : credit <= 0 ? "Paid in full: choose cash, UPI or card." : overLimit ? "This is over the customer's credit limit." : "";
  const walletBlock = pay !== "wallet" ? "" : !customer ? "Choose the customer." : advance < walletPaise ? `Store credit ${rupees(advance)} is less than the ${rupees(walletPaise)} to pay.` : "";
  const empty = lines.length === 0;
  const upiLink = store.data?.upi_id ? `upi://pay?pa=${store.data.upi_id}&pn=${encodeURIComponent(store.data.name || "Shop")}&am=${(due / 100).toFixed(2)}&cu=INR` : "";

  async function charge() {
    if (pay === "cash" && given !== null && given < due) return void toast.error("The cash received is less than the amount to pay.");
    if (giftCode.trim() && giftPaise === 0) return void toast.error("Check the gift card first (type the code and press Check).");
    if (creditBlock) return void toast.error(creditBlock);
    if (walletBlock) return void toast.error(walletBlock);
    if (typedOver) return void toast.error(`You can give at most ${limitBp / 100}% discount. Ask the manager for more.`);
    try {
      const r = await create.mutateAsync({
        lines: lines.map((l) => ({ product_id: l.product.id, qty: formatQtyMilli(l.qtyMilli) })), pay,
        ...(typed && discountText.trim() ? { discount: { mode: discountMode, value: discountText } } : {}),
        ...(preview.coupon ? { coupon: preview.coupon.code } : {}),
        ...(pay === "cash" && given !== null && due > 0 ? { cash_given: cashGiven } : {}),
        ...(pay !== "wallet" && walletPaise > 0 ? { wallet_paise: walletPaise } : {}),
        ...(giftPaise > 0 ? { gift: { code: giftCode.trim(), amount_paise: giftPaise } } : {}),
        ...(customer ? { customer_id: customer.id } : {}),
        ...(totals.pointsUsed > 0 ? { redeem_points: totals.pointsUsed } : {}),
        ...(lines.some((l) => l.scaleG) ? { scale: lines.filter((l) => l.scaleG).map((l) => ({ product_id: l.product.id, grams: l.scaleG ?? 0 })) } : {}),
        ...(pay === "credit" && customer && paidNow.trim() ? { paid_now: paidNow } : {}),
      });
      for (const k of ["loyalty-points", "gift-cards", "gift-card", "customers", "customer"]) qc.invalidateQueries({ queryKey: [k] });   // the points moved: the next bill must see the new balance
      newBill(); // the bill is saved: start fresh at once, so it cannot be charged twice
      setSaved(r.invoice);
      publishThanks(rupees(r.invoice.total_paise));
      if (printSettings.data?.auto_print) autoPrint.mutate(r.invoice.id); // a failure shows a message; the Print button stays on the saved-bill window
    } catch { /* the error toast was shown by the hook; the items stay on the bill */ }
  }

  const Row = ({ label, value, strong }: { label: string; value: string; strong?: boolean }) => (
    <div className={cn("flex justify-between", strong ? "text-lg font-bold" : "text-sm text-muted-foreground")}><span>{label}</span><span className={strong ? "" : "text-foreground"}>{value}</span></div>
  );
  const discountSummary = preview.coupon ? `${preview.coupon.auto ? "Spend discount" : preview.coupon.code}: - ${rupees(preview.coupon.discount_paise)}` : typed && totals.otherDiscount > 0 ? `Discount - ${rupees(totals.otherDiscount)}` : "None added";

  return (
    <div className="space-y-3">
      <div className="space-y-1.5 rounded-xl bg-gradient-to-br from-indigo-500/10 via-indigo-500/5 to-transparent p-3 ring-1 ring-indigo-500/15" data-testid="totals">
        <Row label="Subtotal" value={rupees(totals.subtotal)} />
        {preview.applied.map((o) => <Row key={o.id} label={`Offer: ${o.name}`} value={`- ${rupees(o.amount_paise)}`} />)}
        {preview.coupon && <Row label={`Coupon ${preview.coupon.code}`} value={`- ${rupees(preview.coupon.discount_paise)}`} />}
        {typed && totals.otherDiscount > 0 && <Row label="Discount" value={`- ${rupees(totals.discount - totals.offers - totals.pointsPaise)}`} />}
        {totals.pointsUsed > 0 && <Row label={`Points used (${totals.pointsUsed})`} value={`- ${rupees(totals.pointsPaise)}`} />}
        {totals.tax > 0 && <Row label="GST (in the total)" value={rupees(totals.tax)} />}
        <div className="flex items-center justify-between border-t border-indigo-500/20 pt-2">
          <span className="flex items-center gap-2 text-sm font-medium"><ReceiptIndianRupee className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />Total</span>
          <span className="text-2xl font-bold tracking-tight" data-testid="bill-total">{rupees(totals.total)}</span>
        </div>
        {walletPaise > 0 && <Row label="Paid from store credit" value={`- ${rupees(walletPaise)}`} />}
        {giftPaise > 0 && <Row label="Paid with gift card" value={`- ${rupees(giftPaise)}`} />}
        {(walletPaise > 0 || giftPaise > 0) && <Row label="Left to pay" value={rupees(due)} strong />}
      </div>

      <GiftNotice gifts={preview.gifts} />

      {!creditOff && (
        <AccordionItem title="Customer" testId="customer-accordion" icon={<UserRound className="h-4 w-4" />} open={custOpen} onOpenChange={setCustOpen}
          summary={customer ? [customer.name, customer.phone, loyalty.on && points.data ? `${points.data.balance} pts` : ""].filter(Boolean).join(" · ") : pay === "credit" ? "Needed for udhaar" : "Optional: search or add one"}>
          <CustomerPicker value={customer} onChange={setCustomer} />
          {customer && loyalty.on && points.data && (
            <LoyaltyBox balance={points.data.balance} valuePaise={loyalty.value} minPoints={loyalty.min} text={redeemPoints} onText={setRedeemPoints} willEarn={earnedPoints(totals.total, loyalty.per100)}
              maxPoints={maxRedeemable(points.data.balance, totals.left - Math.min(totals.otherDiscount, totals.left), loyalty.value, loyalty.maxBp, loyalty.min)} />
          )}
        </AccordionItem>
      )}

      {!empty && (
        <AccordionItem title="Coupon & discount" testId="discount-accordion" icon={<TicketPercent className="h-4 w-4" />} open={discOpen} onOpenChange={setDiscOpen} summary={discountSummary}>
          <div className="space-y-3">
            <div className="space-y-1.5" data-testid="coupon-box">
              <Label htmlFor="coupon" className="text-xs">Coupon code</Label>
              {preview.coupon ? (
                <div className="flex items-center justify-between rounded-md border border-emerald-600/40 bg-emerald-50 px-3 py-1.5 text-sm text-emerald-700 dark:bg-emerald-950/30" data-testid="coupon-applied">
                  <span>{preview.coupon.auto ? "Spend discount" : preview.coupon.code} applied: - {rupees(preview.coupon.discount_paise)}</span>{!preview.coupon.auto && <Button type="button" variant="ghost" size="sm" className="h-7 px-2" onClick={() => { setCoupon(""); setCodeText(""); }}>Remove</Button>}</div>
              ) : (
                <div className="flex gap-2"><Input id="coupon" className="h-9 uppercase" placeholder="Enter code" value={codeText} onChange={(e) => setCodeText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); setCoupon(codeText); } }} />
                  <Button type="button" variant="outline" className="h-9" disabled={!codeText.trim()} onClick={() => setCoupon(codeText)}>Apply</Button></div>
              )}
              {!preview.coupon && coupon && preview.couponError && <p className="text-xs font-medium text-destructive" data-testid="coupon-error">{preview.couponError}</p>}
            </div>
            {typed && (
              <div className="space-y-1.5">
                <Label htmlFor="disc" className="flex items-center gap-1 text-xs"><Percent className="h-3 w-3" />Discount{!canDiscount && ` (up to ${limitBp / 100}%)`}</Label>
                <div className="flex gap-2">
                  <div className="inline-flex shrink-0 overflow-hidden rounded-md border" role="group" aria-label="Discount type">
                    {(["amount", "percent"] as const).map((m) => (
                      <Button key={m} type="button" size="sm" variant={discountMode === m ? "default" : "ghost"} className="h-9 w-11 rounded-none px-0" onClick={() => setDiscount(m, discountText)} aria-label={m === "amount" ? "Discount in rupees" : "Discount in percent"}>{m === "amount" ? "₹" : "%"}</Button>
                    ))}
                  </div>
                  <Input id="disc" inputMode="decimal" className="h-9" placeholder={discountMode === "amount" ? "0.00" : "0"} value={discountText} onChange={(e) => setDiscount(discountMode, e.target.value)} />
                </div>
                {typedOver && <p className="text-xs font-medium text-destructive" data-testid="limit-error">Over your limit of {limitBp / 100}%. Ask the manager.</p>}
              </div>
            )}
          </div>
        </AccordionItem>
      )}

      <PrepaidBox total={totals.total} advance={advance} hasCustomer={!!customer} payIsWallet={pay === "wallet"} walletUse={walletPaise} giftUse={giftPaise} />
      <div className="space-y-2">
        <Label className="text-xs uppercase tracking-wide text-muted-foreground">Payment</Label>
        <div className="grid grid-cols-5 gap-1.5" role="group" aria-label="Payment method">
          {METHODS.map((m) => (
            <button key={m.id} type="button" aria-pressed={pay === m.id} disabled={(m.id === "credit" || m.id === "wallet") && creditOff} title={(m.id === "credit" || m.id === "wallet") && creditOff ? "Customers are not included in your plan" : undefined} onClick={() => setPay(m.id)}
              className={cn("flex flex-col items-center gap-1 rounded-xl border px-1 py-2 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50",
                pay === m.id ? "border-indigo-500 bg-indigo-500/10 text-indigo-700 shadow-sm dark:text-indigo-300" : "bg-card hover:bg-accent")}>
              <m.icon className="h-5 w-5" />{m.label}
            </button>
          ))}
        </div>
        {pay === "cash" && (
          <div className="flex items-center gap-2 pt-1">
            <Input inputMode="decimal" className="h-9" placeholder="Cash received" aria-label="Cash received" value={cashGiven} onChange={(e) => setCash(e.target.value)} />
            {given !== null && !empty && (given >= due
              ? <span className="whitespace-nowrap text-sm font-medium text-emerald-600" data-testid="change">Change {rupees(given - due)}</span>
              : <span className="whitespace-nowrap text-sm font-medium text-destructive">Short {rupees(due - given)}</span>)}
          </div>
        )}
        {pay === "credit" && (
          <div className="space-y-2 pt-1" data-testid="udhaar-box">
            {!customer && <p className="text-sm font-medium text-destructive">Choose the customer above.</p>}
            <Input inputMode="decimal" className="h-9" placeholder="Paid now (optional)" aria-label="Paid now" value={paidNow} onChange={(e) => setPaidNow(e.target.value)} />
            {!empty && credit !== null && credit > 0 && <p className="text-sm font-medium" data-testid="on-credit">On udhaar {rupees(credit)}</p>}
            {!empty && creditBlock && customer && <p className="text-sm font-medium text-destructive">{creditBlock}</p>}
          </div>
        )}
        {pay === "wallet" && (
          <div className="space-y-1 pt-1" data-testid="wallet-box">
            {!customer ? <p className="text-sm font-medium text-destructive">Choose the customer above.</p>
              : <p className="text-sm">Store credit <b data-testid="wallet-have">{rupees(advance)}</b>{!empty && !walletBlock && <span className="text-muted-foreground"> · left after this bill {rupees(advance - walletPaise)}</span>}</p>}
            {!empty && walletBlock && customer && <p className="text-sm font-medium text-destructive">{walletBlock}</p>}
          </div>
        )}
        {pay === "upi" && !empty && (upiLink
          ? <div className="flex items-center gap-3 pt-1"><QrCode value={upiLink} size={110} /><p className="text-sm text-muted-foreground">Customer scans to pay <b className="text-foreground">{rupees(totals.total)}</b> to {store.data?.upi_id}.</p></div>
          : <p className="pt-1 text-xs text-muted-foreground">Add your UPI id in Store Settings to show a payment QR here.</p>)}
      </div>

      <NeedShiftNotice />
      <HeldBills />
      <div className="flex gap-2">
        <Button variant="outline" className="h-12" disabled={empty} onClick={newBill}><Trash2 className="mr-1.5 h-4 w-4" />Clear</Button>
        <LoadingButton type="button" className="h-12 flex-1 bg-indigo-600 text-base text-white hover:bg-indigo-700" isLoading={create.isPending} loadingText="Saving…" disabled={empty || preview.pending || typedOver || (pay === "credit" && !!creditBlock)} onClick={charge}>
          {!create.isPending && !preview.pending && <BadgeCheck className="mr-2 h-5 w-5" />}{create.isPending ? "Saving…" : preview.pending ? "Checking offers…" : pay === "credit" ? `Put ${rupees(credit !== null && credit > 0 ? credit : due)} on udhaar` : `Charge ${rupees(due)}`}
        </LoadingButton>
      </div>
      <BillSavedDialog invoice={saved} onClose={() => setSaved(null)} />
    </div>
  );
}
