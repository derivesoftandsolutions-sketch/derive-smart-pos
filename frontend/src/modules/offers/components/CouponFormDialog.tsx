"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Switch } from "@/components/ui/switch";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { type Coupon, useSaveCoupon } from "../api";

const BLANK = { code: "", kind: "percent", percent: "", rupees: "", min: "", cap: "", limit: "", starts: "", ends: "", auto: false };
const rs = (p: number) => (p ? String(p / 100) : "");

/** Make or change a coupon code. The customer tells the cashier the code; it takes money off the whole bill after the offers. */
export function CouponFormDialog({ open, onClose, coupon }: { open: boolean; onClose: () => void; coupon?: Coupon }) {
  const save = useSaveCoupon(coupon?.id);
  const [v, setV] = useState(BLANK);
  useEffect(() => {
    if (!open) return;
    setV(coupon ? { code: coupon.code, kind: coupon.kind, percent: coupon.kind === "percent" ? String(coupon.percent_bp / 100) : "", rupees: rs(coupon.amount_paise), min: rs(coupon.min_bill_paise),
      cap: rs(coupon.max_discount_paise), limit: coupon.usage_limit ? String(coupon.usage_limit) : "", starts: coupon.starts_on ?? "", ends: coupon.ends_on ?? "", auto: coupon.auto } : BLANK);
  }, [open, coupon]);
  const set = (k: Exclude<keyof typeof BLANK, "auto">, x: string) => setV((c) => ({ ...c, [k]: x }));
  const money = (t: string) => (t.trim() === "" ? 0 : toPaise(t));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const min = money(v.min), cap = money(v.cap), amt = money(v.rupees);
    if (min === null || cap === null || amt === null) return void toast.error("Check the rupee amounts.");
    if (v.auto && !min) return void toast.error("An automatic discount needs the bill amount that earns it.");
    const limit = v.limit.trim() === "" ? 0 : Number(v.limit);
    if (!Number.isInteger(limit) || limit < 0) return void toast.error("Times it can be used: a whole number, or empty for no limit.");
    const body: Record<string, unknown> = { code: v.code, kind: v.kind, min_bill_paise: min, usage_limit: limit, starts_on: v.starts, ends_on: v.ends, auto: v.auto };
    if (v.kind === "percent") { body.percent = v.percent.trim(); body.max_discount_paise = cap; } else { if (!amt) return void toast.error("Rupees off: type an amount like 50."); body.amount_paise = amt; }
    try { await save.mutateAsync(body); } catch { return; }
    toast.success(coupon ? "Coupon saved" : "Coupon created"); onClose();
  }

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg" data-testid="coupon-form">
        <DialogHeader><DialogTitle>{coupon ? "Change coupon" : "New coupon"}</DialogTitle><DialogDescription>The cashier types the code at billing. It cannot be used together with a typed discount.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2"><Label htmlFor="ccode">Code</Label><Input id="ccode" value={v.code} maxLength={20} onChange={(e) => set("code", e.target.value.toUpperCase())} placeholder="DIWALI10" autoFocus /></div>
          <div className="space-y-2"><Label htmlFor="ckind">Type</Label>
            <Select value={v.kind} onValueChange={(x) => set("kind", x)}><SelectTrigger id="ckind" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="percent">Percent off the bill</SelectItem><SelectItem value="amount">Rupees off the bill</SelectItem></SelectContent></Select></div>
          {v.kind === "percent"
            ? <><div className="space-y-2"><Label htmlFor="cpct">Percent off</Label><Input id="cpct" inputMode="decimal" value={v.percent} onChange={(e) => set("percent", e.target.value)} placeholder="10" /></div>
              <div className="space-y-2"><Label htmlFor="ccap">Largest discount, rupees (optional)</Label><Input id="ccap" inputMode="decimal" value={v.cap} onChange={(e) => set("cap", e.target.value)} placeholder="200" /></div></>
            : <div className="space-y-2 sm:col-span-2"><Label htmlFor="crup">Rupees off</Label><Input id="crup" inputMode="decimal" value={v.rupees} onChange={(e) => set("rupees", e.target.value)} placeholder="50" /></div>}
          <div className="space-y-2"><Label htmlFor="cmin">Smallest bill, rupees (optional)</Label><Input id="cmin" inputMode="decimal" value={v.min} onChange={(e) => set("min", e.target.value)} placeholder="500" /></div>
          <div className="space-y-2"><Label htmlFor="climit">Times it can be used (optional)</Label><Input id="climit" inputMode="numeric" value={v.limit} onChange={(e) => set("limit", e.target.value)} placeholder="100" /></div>
          <div className="flex items-center justify-between gap-3 rounded-md border p-3 sm:col-span-2"><div><Label htmlFor="cauto">Apply by itself</Label><p className="text-xs text-muted-foreground">No code to type: when the bill reaches the smallest bill above, this discount is taken off at billing. The code is just its name on the bill.</p></div><Switch id="cauto" checked={v.auto} onCheckedChange={(x) => setV((s) => ({ ...s, auto: x }))} /></div>
          <div className="space-y-2"><Label htmlFor="cstart">Starts (optional)</Label><Input id="cstart" type="date" value={v.starts} onChange={(e) => set("starts", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="cend">Ends (optional)</Label><Input id="cend" type="date" value={v.ends} min={v.starts || undefined} onChange={(e) => set("ends", e.target.value)} /></div>
          <div className="sm:col-span-2"><LoadingButton type="submit" className="w-full" isLoading={save.isPending} loadingText="Saving...">{coupon ? "Save coupon" : "Create coupon"}</LoadingButton></div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
