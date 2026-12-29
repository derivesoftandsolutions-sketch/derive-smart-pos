"use client";
import { useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { toMilli } from "../api";
import { type Variant, useMaterials, useVariantAction } from "../packApi";
import { type Picked, ProductPick } from "./ProductPick";

const ru = (p: number) => (p ? String(p / 100) : "");
const blank = { label: "", size: "", packing: "", labour: "", electricity: "", other: "", margin: "", material: "none" };

/** A pack size: which bulk oil goes into which sellable pack product, in what bottle, with which charges. */
export function VariantDialog({ open, row, onClose }: { open: boolean; row: Variant | null; onClose: () => void }) {
  const act = useVariantAction();
  const mats = useMaterials("", false);
  const [oil, setOil] = useState<Picked | null>(null);
  const [pack, setPack] = useState<Picked | null>(null);
  const [f, setF] = useState(blank);
  const [seen, setSeen] = useState<string | null>(null);
  const key = open ? (row?.id ?? "new") : null;
  if (key !== seen) {
    setSeen(key); setOil(null); setPack(null);
    setF(row ? { label: row.label, size: String(row.size_milli / 1000), packing: ru(row.packing_paise), labour: ru(row.labour_paise), electricity: ru(row.electricity_paise), other: ru(row.other_paise), margin: String(row.margin_bp / 100), material: row.material?.id ?? "none" } : blank);
  }
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const size = toMilli(f.size), money = [f.packing, f.labour, f.electricity, f.other].map((t) => (t.trim() ? toPaise(t) : 0));
    const margin = f.margin.trim() ? Math.round(Number(f.margin) * 100) : 0;
    if (!f.label.trim() || !size || money.includes(null) || !Number.isFinite(margin) || margin < 0) return void toast.error("Check the name, the oil in one pack and the charges.");
    if (!row && (!oil || !pack)) return void toast.error("Choose the bulk oil and the pack product.");
    const body = { label: f.label, size_milli: size, packing_paise: money[0], labour_paise: money[1], electricity_paise: money[2], other_paise: money[3], margin_bp: margin, material_id: f.material === "none" ? null : f.material };
    try {
      await act.mutateAsync({ id: row?.id, body: row ? body : { ...body, oil_product_id: oil!.id, pack_product_id: pack!.id } });
      toast.success("Saved"); onClose();
    } catch { /* the hook showed the error */ }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl" data-testid="variant-dialog">
        <DialogHeader><DialogTitle>{row ? `Edit ${row.label}` : "New pack size"}</DialogTitle>
          <DialogDescription>{row ? `${row.oil.name} into ${row.pack.name}.` : "Make the pack as an ordinary product first (counted in pcs), then link it here to the bulk oil."}</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          {!row && <div className="grid gap-4 sm:grid-cols-2"><ProductPick label="Bulk oil" value={oil} onChange={setOil} testId="vpick-oil" /><ProductPick label="Pack product" value={pack} onChange={setPack} testId="vpick-pack" /></div>}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2"><Label htmlFor="v-label">Name</Label><Input id="v-label" placeholder="500 ml" maxLength={60} value={f.label} onChange={set("label")} /></div>
            <div className="space-y-2"><Label htmlFor="v-size">Oil in one pack (litres or kg)</Label><Input id="v-size" inputMode="decimal" placeholder="0.5" value={f.size} onChange={set("size")} /></div>
            <div className="space-y-2"><Label>Bottle or can</Label><Select value={f.material} onValueChange={(v) => setF((x) => ({ ...x, material: v }))}><SelectTrigger aria-label="Bottle or can"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="none">None</SelectItem>{(mats.data?.items ?? []).map((m) => <SelectItem key={m.id} value={m.id}>{m.name}</SelectItem>)}</SelectContent></Select></div>
            <div className="space-y-2"><Label htmlFor="v-margin">Margin on cost (%)</Label><Input id="v-margin" inputMode="decimal" placeholder="20" value={f.margin} onChange={set("margin")} /></div>
            <div className="space-y-2"><Label htmlFor="v-pack">Packing per pack (₹)</Label><Input id="v-pack" inputMode="decimal" value={f.packing} onChange={set("packing")} /></div>
            <div className="space-y-2"><Label htmlFor="v-lab">Labour per pack (₹)</Label><Input id="v-lab" inputMode="decimal" value={f.labour} onChange={set("labour")} /></div>
            <div className="space-y-2"><Label htmlFor="v-ele">Electricity per pack (₹)</Label><Input id="v-ele" inputMode="decimal" value={f.electricity} onChange={set("electricity")} /></div>
            <div className="space-y-2"><Label htmlFor="v-oth">Other per pack (₹)</Label><Input id="v-oth" inputMode="decimal" value={f.other} onChange={set("other")} /></div>
          </div>
          {row && <div className="flex items-center gap-2"><Switch id="v-act" checked={row.is_active} onCheckedChange={(on) => act.mutate({ id: row.id, body: { is_active: on } }, { onSuccess: onClose })} /><Label htmlFor="v-act">In use (turn off to hide it)</Label></div>}
          {row && <p className="text-xs text-muted-foreground">Now costs {rupees(row.cost_paise)} a pack; suggested price {rupees(row.suggested_paise)}. Set the selling price on the product itself.</p>}
          <LoadingButton type="submit" isLoading={act.isPending} className="w-full" data-testid="variant-save">Save pack size</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
