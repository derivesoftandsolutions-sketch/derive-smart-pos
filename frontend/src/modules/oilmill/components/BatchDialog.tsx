"use client";
import { useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { toMilli, useCreateBatch } from "../api";
import { type Picked, ProductPick } from "./ProductPick";

/** Record one pressing: the seed that went in, the oil and cake that came out. Stock moves when it is saved. */
export function BatchDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const create = useCreateBatch();
  const [seed, setSeed] = useState<Picked | null>(null);
  const [oil, setOil] = useState<Picked | null>(null);
  const [cake, setCake] = useState<Picked | null>(null);
  const [f, setF] = useState({ vendor: "", seedQty: "", seedCost: "", oilQty: "", cakeQty: "", cakeRate: "", note: "" });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  const seedMilli = toMilli(f.seedQty), oilMilli = toMilli(f.oilQty), cakeMilli = f.cakeQty.trim() ? toMilli(f.cakeQty) : 0;
  const cost = toPaise(f.seedCost), rate = f.cakeRate.trim() ? toPaise(f.cakeRate) : 0;
  const preview = seedMilli && oilMilli && cost !== null && cakeMilli !== null && rate !== null
    ? Math.floor((Math.max(0, cost - Math.floor((cakeMilli * rate) / 1000)) * 1000) / oilMilli) : null;
  function close() { setSeed(null); setOil(null); setCake(null); setF({ vendor: "", seedQty: "", seedCost: "", oilQty: "", cakeQty: "", cakeRate: "", note: "" }); onClose(); }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!seed || !oil) return void toast.error("Choose the seed and the oil.");
    if (!seedMilli || !oilMilli || cost === null || cakeMilli === null || rate === null) return void toast.error("Check the quantities and the seed cost.");
    if (cakeMilli > 0 && !cake) return void toast.error("Choose the cake product.");
    try {
      await create.mutateAsync({ seed_product_id: seed.id, oil_product_id: oil.id, ...(cakeMilli > 0 && cake ? { cake_product_id: cake.id } : {}), vendor_name: f.vendor, seed_milli: seedMilli,
        seed_cost_paise: cost, oil_milli: oilMilli, cake_milli: cakeMilli, cake_rate_paise: rate, note: f.note });
      toast.success("Batch saved. Stock is updated.");
      close();
    } catch { /* the hook showed the error */ }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && close()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl" data-testid="batch-dialog">
        <DialogHeader><DialogTitle>New pressing batch</DialogTitle><DialogDescription>Seed goes out of stock; oil and cake come in. Quantities are in the products' own units (kg or litres).</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <ProductPick label="Seed used" value={seed} onChange={setSeed} testId="pick-seed" />
            <ProductPick label="Oil made" value={oil} onChange={setOil} testId="pick-oil" />
            <div className="space-y-2"><Label htmlFor="b-seedqty">Seed quantity</Label><Input id="b-seedqty" inputMode="decimal" value={f.seedQty} onChange={set("seedQty")} placeholder="100" /></div>
            <div className="space-y-2"><Label htmlFor="b-seedcost">Seed cost in all (₹)</Label><Input id="b-seedcost" inputMode="decimal" value={f.seedCost} onChange={set("seedCost")} placeholder="10000" /></div>
            <div className="space-y-2"><Label htmlFor="b-oilqty">Oil quantity</Label><Input id="b-oilqty" inputMode="decimal" value={f.oilQty} onChange={set("oilQty")} placeholder="35" /></div>
            <div className="space-y-2"><Label htmlFor="b-vendor">Seed bought from (optional)</Label><Input id="b-vendor" maxLength={120} value={f.vendor} onChange={set("vendor")} /></div>
            <div className="space-y-2"><Label htmlFor="b-cakeqty">Cake quantity (optional)</Label><Input id="b-cakeqty" inputMode="decimal" value={f.cakeQty} onChange={set("cakeQty")} placeholder="60" /></div>
            <div className="space-y-2"><Label htmlFor="b-cakerate">Cake worth per kg (₹)</Label><Input id="b-cakerate" inputMode="decimal" value={f.cakeRate} onChange={set("cakeRate")} placeholder="30" /></div>
          </div>
          {(cakeMilli ?? 0) > 0 && <ProductPick label="Cake product" value={cake} onChange={setCake} testId="pick-cake" />}
          <div className="space-y-2"><Label htmlFor="b-note">Note (optional)</Label><Input id="b-note" maxLength={200} value={f.note} onChange={set("note")} /></div>
          {preview !== null && <p className="rounded-md bg-muted p-3 text-sm" data-testid="batch-preview">Cost of one unit of oil: <b>{rupees(preview)}</b> (the cake's worth is taken off the seed cost).</p>}
          <LoadingButton type="submit" isLoading={create.isPending} className="w-full" data-testid="batch-save">Save batch</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
