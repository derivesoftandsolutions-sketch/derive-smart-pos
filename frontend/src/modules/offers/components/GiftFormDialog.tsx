"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ImagePicker } from "@/components/shared/ImagePicker";
import { type Gift, useSaveGift } from "../api";
import { ScopePicker } from "./ScopePicker";

const BLANK = { name: "", trigger: "spend" as "qty" | "spend", min: "", worth: "", scope: "product" as "product" | "category", ids: [] as string[], buy: "1", stock: "", starts: "", ends: "" };

/** Make or change a gift: its name, its picture, and what the customer must buy (one gift for every `buy` units of the chosen products or categories). */
export function GiftFormDialog({ open, onClose, gift }: { open: boolean; onClose: () => void; gift?: Gift }) {
  const save = useSaveGift(gift?.id);
  const [v, setV] = useState(BLANK);
  const [file, setFile] = useState<File | null>(null);       // a picture chosen but not saved yet
  const [preview, setPreview] = useState<string | null>(null);
  const [removed, setRemoved] = useState(false);
  useEffect(() => {
    if (!open) return;
    setV(gift ? { name: gift.name, trigger: gift.trigger, min: gift.min_bill_paise ? String(gift.min_bill_paise / 100) : "", worth: gift.worth_paise ? String(gift.worth_paise / 100) : "", scope: gift.scope, ids: gift.scope_ids, buy: String(gift.buy_qty), stock: gift.stock === null ? "" : String(gift.stock), starts: gift.starts_on ?? "", ends: gift.ends_on ?? "" } : BLANK);
    setFile(null); setPreview(null); setRemoved(false);
  }, [open, gift]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  const set = <K extends keyof typeof BLANK>(k: K, x: (typeof BLANK)[K]) => setV((c) => ({ ...c, [k]: x }));
  const shown = preview ?? (!removed ? gift?.thumb_url ?? null : null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const spend = v.trigger === "spend";
    const buy = spend ? 1 : Number(v.buy);
    if (!Number.isInteger(buy) || buy < 1) return void toast.error("Units to buy: a whole number like 1 or 2.");
    const toPaise = (t: string) => Math.round(Number(t) * 100);
    if (spend && !(Number(v.min) > 0)) return void toast.error("Enter the bill amount that wins this gift, like 1500.");
    if (v.worth.trim() && !(Number(v.worth) >= 0)) return void toast.error("What the gift is worth: an amount like 600.");
    const stock = v.stock.trim() === "" ? null : Number(v.stock);
    if (stock !== null && (!Number.isInteger(stock) || stock < 0)) return void toast.error("Gifts in stock: a whole number, or leave it empty.");
    const body = { name: v.name, trigger: v.trigger, min_bill_paise: spend ? toPaise(v.min) : 0, worth_paise: v.worth.trim() ? toPaise(v.worth) : 0, scope: v.scope, scope_ids: v.ids, buy_qty: buy, stock, starts_on: v.starts, ends_on: v.ends };
    try { await save.mutateAsync({ body, file, removePicture: removed }); } catch { return; }
    toast.success(gift ? "Gift saved" : "Gift created"); onClose();
  }

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg" data-testid="gift-form">
        <DialogHeader><DialogTitle>{gift ? "Change gift" : "New gift"}</DialogTitle><DialogDescription>When the bill wins it, the gift shows at billing and is printed on the invoice, like “For a purchase of ₹1,500 you won: Steel plate (worth ₹600)”.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2 sm:col-span-2"><Label htmlFor="gname">Gift name</Label><Input id="gname" value={v.name} maxLength={60} onChange={(e) => set("name", e.target.value)} placeholder="Steel glass" autoFocus /></div>
          <div className="space-y-2 sm:col-span-2"><Label>Gift picture</Label>
            <div><ImagePicker single alt="Gift" max={1} busy={save.isPending} images={shown ? [{ id: "gift", url: shown, primary: false }] : []}
              onAdd={(f) => { setFile(f[0]); setRemoved(false); setPreview(URL.createObjectURL(f[0])); }}
              onRemove={() => { setFile(null); setPreview(null); setRemoved(true); }} onMakePrimary={() => {}} /></div></div>
          <div className="space-y-2"><Label htmlFor="gtrig">Gift is won when</Label>
            <Select value={v.trigger} onValueChange={(x) => set("trigger", x as "qty" | "spend")}><SelectTrigger id="gtrig" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="spend">The bill reaches an amount</SelectItem><SelectItem value="qty">Customer buys chosen items</SelectItem></SelectContent></Select></div>
          <div className="space-y-2"><Label htmlFor="gworth">Gift worth (printed on the bill)</Label><Input id="gworth" inputMode="decimal" value={v.worth} onChange={(e) => set("worth", e.target.value)} placeholder="600" /></div>
          {v.trigger === "spend" ? (
            <div className="space-y-2 sm:col-span-2"><Label htmlFor="gmin">Bill amount that wins it (₹)</Label><Input id="gmin" inputMode="decimal" value={v.min} onChange={(e) => set("min", e.target.value)} placeholder="1500" /><p className="text-xs text-muted-foreground">Counted after offers. One gift per bill.</p></div>
          ) : (<>
          <div className="space-y-2"><Label htmlFor="gscope">Given when the bill has</Label>
            <Select value={v.scope} onValueChange={(x) => { set("scope", x as "product" | "category"); set("ids", []); }}><SelectTrigger id="gscope" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="product">Chosen products</SelectItem><SelectItem value="category">Chosen categories</SelectItem></SelectContent></Select></div>
          <div className="space-y-2"><Label htmlFor="gbuy">Units for one gift</Label><Input id="gbuy" inputMode="numeric" value={v.buy} onChange={(e) => set("buy", e.target.value)} placeholder="1" /></div>
          <div className="sm:col-span-2"><ScopePicker scope={v.scope} ids={v.ids} known={gift?.scope_names} onChange={(x) => set("ids", x)} /></div></>)}
          <div className="space-y-2"><Label htmlFor="gstock">Gifts in stock (optional)</Label><Input id="gstock" inputMode="numeric" value={v.stock} onChange={(e) => set("stock", e.target.value)} placeholder="not counted" /></div>
          <div className="hidden sm:block" />
          <div className="space-y-2"><Label htmlFor="gstart">Starts (optional)</Label><Input id="gstart" type="date" value={v.starts} onChange={(e) => set("starts", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="gend">Ends (optional)</Label><Input id="gend" type="date" value={v.ends} min={v.starts || undefined} onChange={(e) => set("ends", e.target.value)} /></div>
          <div className="sm:col-span-2"><LoadingButton type="submit" className="w-full" isLoading={save.isPending} loadingText="Saving...">{gift ? "Save gift" : "Create gift"}</LoadingButton></div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
