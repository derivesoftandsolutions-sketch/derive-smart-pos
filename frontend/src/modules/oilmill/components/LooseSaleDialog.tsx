"use client";
import { useState } from "react";
import { toast } from "sonner";
import { ApiError, get } from "@/lib/api";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { usePos } from "@/store/pos.store";
import type { Product } from "@/types";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { showQty, toMilli } from "../api";
import { askQuote, useBoard } from "../boardApi";

/** Loose oil at the till: by quantity ("1.5 litres") or by rupee amount ("₹100 of oil"). Only offered while the owner's loose-sale switch is on. */
export function LooseSaleDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const board = useBoard(open);
  const [pid, setPid] = useState("");
  const [mode, setMode] = useState<"qty" | "amount">("amount");
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const row = board.data?.items.find((r) => r.product.id === pid);
  async function add(e: React.FormEvent) {
    e.preventDefault();
    const n = mode === "qty" ? toMilli(value) : toPaise(value);
    if (!row || !n) return void toast.error("Choose the oil and enter a quantity or an amount.");
    setBusy(true);
    try {
      const q = await askQuote({ product_id: row.product.id, ...(mode === "qty" ? { qty_milli: n } : { amount_paise: n }) });
      const p = (await get<{ product: Product }>(`/catalog/products/${row.product.id}/`)).product;
      usePos.getState().add(p, q.qty_milli);
      toast.success(`${showQty(q.qty_milli)} ${row.product.unit} of ${row.product.name} added: ${rupees(q.total_paise)}`);
      setValue(""); onClose();
    } catch (err) { toast.error(err instanceof ApiError ? err.message : "Could not add the oil."); } finally { setBusy(false); }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md" data-testid="loose-dialog">
        <DialogHeader><DialogTitle>Loose oil</DialogTitle><DialogDescription>Sold from the bulk stock at today's board price.</DialogDescription></DialogHeader>
        <form onSubmit={add} className="space-y-4">
          <div className="space-y-2"><Label>Oil</Label>
            <div className="grid gap-2" role="listbox" aria-label="Oil">{(board.data?.items ?? []).map((r) => (
              <Button key={r.product.id} type="button" role="option" aria-selected={pid === r.product.id} variant={pid === r.product.id ? "default" : "outline"} className="justify-between" onClick={() => setPid(r.product.id)}>
                <span>{r.product.name}</span><span>{rupees(r.price_paise)} / {r.product.unit}</span></Button>))}
              {board.data && board.data.items.length === 0 && <p className="text-sm text-muted-foreground">No oil has a board price yet. Set one under Board Price.</p>}</div></div>
          <div className="flex gap-2"><Button type="button" size="sm" variant={mode === "amount" ? "default" : "outline"} onClick={() => { setMode("amount"); setValue(""); }}>By amount (₹)</Button>
            <Button type="button" size="sm" variant={mode === "qty" ? "default" : "outline"} onClick={() => { setMode("qty"); setValue(""); }}>By quantity</Button></div>
          <div className="space-y-2"><Label htmlFor="l-val">{mode === "amount" ? "Amount (₹)" : `Quantity (${row?.product.unit ?? "litres"})`}</Label><Input id="l-val" inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)} /></div>
          <LoadingButton type="submit" isLoading={busy} className="w-full" data-testid="loose-add">Add to bill</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
