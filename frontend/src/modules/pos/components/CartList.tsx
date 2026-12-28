"use client";
import { useEffect, useState } from "react";
import { Minus, Plus, Scale, ShoppingCart, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { formatQtyMilli, lineGross, parseQtyMilli } from "@/lib/billing";
import { rupees } from "@/lib/utils";
import { usePos, type CartLine } from "@/store/pos.store";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCatalogSettings } from "@/modules/catalog/api";
import { useBillPreview } from "../useBillPreview";

function QtyBox({ line }: { line: CartLine }) {
  const { product: p, qtyMilli } = line;
  const setQty = usePos((s) => s.setQty);
  const remove = usePos((s) => s.remove);
  const settings = useCatalogSettings();
  const [text, setText] = useState(formatQtyMilli(qtyMilli));
  useEffect(() => setText(formatQtyMilli(qtyMilli)), [qtyMilli]);
  const cap = p.track_stock && !settings.data?.allow_negative_stock ? p.stock_milli : Infinity;

  function change(next: number) {
    if (next <= 0) return remove(p.id);
    if (next > cap) { toast.error(`Only ${p.stock} ${p.unit} of ${p.name} in stock.`); return setText(formatQtyMilli(qtyMilli)); }
    setQty(p.id, next);
  }
  function commit() {
    const parsed = parseQtyMilli(text, p.unit_decimals);
    if (parsed === null) { if (text.trim() === "0") return remove(p.id); toast.error(p.unit_decimals ? "Type a quantity like 2 or 1.5." : "This unit sells in whole numbers."); return setText(formatQtyMilli(qtyMilli)); }
    change(parsed);
  }
  return (
    <div className="flex items-center gap-1">
      <Button size="icon" variant="outline" className="h-9 w-9" aria-label={`Less ${p.name}`} onClick={() => change(qtyMilli - 1000)}><Minus className="h-3 w-3" /></Button>
      <Input value={text} onChange={(e) => setText(e.target.value)} onBlur={commit} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
        className="h-9 w-14 px-1 text-center text-sm" inputMode="decimal" aria-label={`Quantity ${p.name}`} />
      <Button size="icon" variant="outline" className="h-9 w-9" aria-label={`More ${p.name}`} onClick={() => change(qtyMilli + 1000)}><Plus className="h-3 w-3" /></Button>
    </div>
  );
}

/** The items on the bill. */
export function CartList() {
  const lines = usePos((s) => s.lines);
  const remove = usePos((s) => s.remove);
  const { byProduct } = useBillPreview();
  if (lines.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-2 py-12 text-muted-foreground" data-testid="cart-empty">
        <span className="flex h-16 w-16 items-center justify-center rounded-full bg-indigo-500/10 text-indigo-500"><ShoppingCart className="h-8 w-8" /></span><p className="text-sm">The bill is empty. Pick a product or scan one.</p>
      </div>
    );
  }
  return (
    <ul className="divide-y" data-testid="cart">
      {lines.map((l) => (
        <li key={l.product.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 sm:flex-nowrap" data-testid="cart-line">
          <div className="w-full min-w-0 sm:w-auto sm:flex-1">
            <div className="line-clamp-2 text-sm font-medium">{l.product.name}{l.scaleG ? <Scale className="ml-1.5 inline h-3.5 w-3.5 text-indigo-500" aria-label="Weighed on the scale" /> : null}</div>
            <div className="text-xs text-muted-foreground">{rupees(l.product.price_paise)} / {l.product.unit}</div>
            {!!byProduct[l.product.id] && <div className="text-xs font-medium text-emerald-600" data-testid="line-offer">Offer: you save {rupees(byProduct[l.product.id])}</div>}
          </div>
          <QtyBox line={l} />
          <div className="ml-auto w-20 text-right text-sm font-semibold sm:ml-0">{rupees(lineGross(l.product.price_paise, l.qtyMilli))}</div>
          <Button size="icon" variant="ghost" className="h-9 w-9 text-muted-foreground hover:text-destructive" aria-label={`Remove ${l.product.name}`} onClick={() => remove(l.product.id)}><Trash2 className="h-4 w-4" /></Button>
        </li>
      ))}
    </ul>
  );
}
