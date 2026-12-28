"use client";
import { useMemo, useState } from "react";
import { Printer } from "lucide-react";
import { billTotals } from "@/lib/billing";
import { printHtml } from "@/lib/printHtml";
import { rupees } from "@/lib/utils";
import type { Product } from "@/types";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { QrCode } from "@/components/shared/qr/QrCode";
import { scanCode } from "@/modules/catalog/api";
import { ean13Svg, isPlu, qrPayload, weightEan } from "../labels";
import { kgText, qtyFromGrams } from "../logic";
import { LABEL_SIZES, packLabelHtml } from "../packLabel";

interface Props { open: boolean; onOpenChange: (o: boolean) => void; product: Product | null; grams: number }

/** A label for a weighed pack: name, weight, price and a barcode or QR the cashier scans later, so the pack's weight comes with it. */
export function PackLabelDialog({ open, onOpenChange, product, grams }: Props) {
  const [copies, setCopies] = useState("1");
  const [sizeId, setSizeId] = useState(LABEL_SIZES[0].id);
  const [pick, setPick] = useState<"ean" | "qr">("ean");
  const info = useMemo(() => {
    if (!product) return null;
    const qty = qtyFromGrams(product.unit, grams) ?? 0;
    const price = billTotals([{ priceP: product.price_paise, qtyMilli: qty, taxBp: product.gst_rate_bp, inclusive: product.tax_inclusive }], 0).total;
    const ean = weightEan(product.barcode ?? "", grams);
    const qrCode = scanCode(product);
    return { price, ean, qr: qrCode ? qrPayload(qrCode, grams) : null };
  }, [product, grams]);
  if (!product || !info) return null;
  const kind: "ean" | "qr" = pick === "ean" && info.ean ? "ean" : "qr";
  const code = kind === "ean" ? info.ean : info.qr;
  const size = LABEL_SIZES.find((s) => s.id === sizeId) ?? LABEL_SIZES[0];
  const count = Math.max(1, Math.min(200, Number.parseInt(copies, 10) || 1));
  const date = new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "2-digit", year: "2-digit" });

  async function print() {
    if (!code) return;
    printHtml(await packLabelHtml({ title: product!.name, weight: kgText(grams), price: rupees(info!.price), date, kind, code, size, copies: count }), `Label ${product!.name}`);
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md" data-testid="pack-label">
        <DialogHeader><DialogTitle>Label for a {kgText(grams)} pack</DialogTitle><DialogDescription>Stick it on the pack. When the cashier scans it, the weight comes with it and the bill uses today&apos;s price.</DialogDescription></DialogHeader>
        <div className="space-y-3 rounded-lg border p-4">
          <div className="flex items-baseline justify-between gap-3"><p className="font-medium leading-tight">{product.name}</p><p className="font-semibold">{rupees(info.price)}</p></div>
          <p className="text-sm text-muted-foreground">{kgText(grams)} · packed {date}</p>
          <div className="flex min-h-[80px] items-center justify-center rounded bg-white p-2">
            {!code ? <p className="text-sm text-muted-foreground">This product has no scan code yet. Open it in Products and generate its QR code.</p>
              : kind === "ean" ? <div className="w-56 text-center text-black"><div className="h-16 [&>svg]:h-full [&>svg]:w-full" dangerouslySetInnerHTML={{ __html: ean13Svg(code, 60) }} /><p className="font-mono text-xs tracking-widest" data-testid="label-code">{code}</p></div>
              : <div className="flex items-center gap-3 text-black"><QrCode value={code} size={90} /><p className="break-all font-mono text-xs" data-testid="label-code">{code}</p></div>}
          </div>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div className="space-y-1"><Label htmlFor="lk">Code</Label>
            <Select value={kind} onValueChange={(x) => setPick(x as "ean" | "qr")}><SelectTrigger id="lk"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="ean" disabled={!info.ean}>Barcode</SelectItem><SelectItem value="qr" disabled={!info.qr}>QR code</SelectItem></SelectContent></Select></div>
          <div className="space-y-1"><Label htmlFor="lc">Labels</Label><Input id="lc" inputMode="numeric" value={copies} onChange={(e) => setCopies(e.target.value)} /></div>
          <div className="space-y-1"><Label htmlFor="ls">Size</Label>
            <Select value={sizeId} onValueChange={setSizeId}><SelectTrigger id="ls"><SelectValue /></SelectTrigger><SelectContent>{LABEL_SIZES.map((s) => <SelectItem key={s.id} value={s.id}>{s.id.replace("x", "×")} mm</SelectItem>)}</SelectContent></Select></div>
        </div>
        {!info.ean && <p className="text-xs text-muted-foreground">For a barcode label, give the product a 5-digit barcode such as 00012 (Products → edit → Barcode). The QR code works with any code.</p>}
        {!isPlu(product.barcode ?? "") && product.barcode ? <p className="text-xs text-muted-foreground">This product&apos;s barcode is not exactly 5 digits.</p> : null}
        <Button onClick={print} disabled={!code}><Printer className="mr-2 h-4 w-4" />Print {count} label{count > 1 ? "s" : ""}</Button>
      </DialogContent>
    </Dialog>
  );
}
