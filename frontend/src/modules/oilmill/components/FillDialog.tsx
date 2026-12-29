"use client";
import { useState } from "react";
import { toast } from "sonner";
import { rupees } from "@/lib/utils";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { showQty, useBatches } from "../api";
import { type Variant, useFillAction } from "../packApi";

/** Fill packs from bulk oil: bulk oil and a bottle go out, a finished pack comes in. */
export function FillDialog({ variant, onClose }: { variant: Variant | null; onClose: () => void }) {
  const act = useFillAction();
  const batches = useBatches("", "active", !!variant);
  const [packs, setPacks] = useState("");
  const [batch, setBatch] = useState("none");
  const n = /^\d+$/.test(packs.trim()) ? Number(packs) : 0;
  const mine = (batches.data?.items ?? []).filter((b) => b.oil.id === variant?.oil.id);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!variant || !n) return void toast.error("Enter how many packs you filled.");
    try {
      await act.mutateAsync({ body: { variant_id: variant.id, packs: n, ...(batch !== "none" ? { batch_id: batch } : {}) } });
      toast.success(`${n} packs filled. Stock is updated.`); setPacks(""); setBatch("none"); onClose();
    } catch { /* the hook showed the error */ }
  }
  return (
    <Dialog open={!!variant} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md" data-testid="fill-dialog">
        <DialogHeader><DialogTitle>Fill {variant?.label}</DialogTitle><DialogDescription>{variant?.oil.name} into {variant?.pack.name}{variant?.material && `, in ${variant.material.name}`}.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-2"><Label htmlFor="f-packs">Packs filled</Label><Input id="f-packs" inputMode="numeric" value={packs} onChange={(e) => setPacks(e.target.value)} /></div>
          <div className="space-y-2"><Label>Cost taken from</Label>
            <Select value={batch} onValueChange={setBatch}><SelectTrigger aria-label="Batch"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="none">The oil's latest cost</SelectItem>{mine.map((b) => <SelectItem key={b.id} value={b.id}>{b.number} · {rupees(b.oil_unit_paise)} a unit</SelectItem>)}</SelectContent></Select></div>
          {variant && n > 0 && <p className="rounded-md bg-muted p-3 text-sm" data-testid="fill-preview">Uses {showQty(n * variant.size_milli)} {variant.oil.unit} of bulk oil{variant.material && ` and ${n} × ${variant.material.name}`}.</p>}
          <LoadingButton type="submit" isLoading={act.isPending} className="w-full" data-testid="fill-save">Fill</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
