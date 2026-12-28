"use client";
import { useState } from "react";
import { QrCode as QrIcon } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { QrCode } from "@/components/shared/qr/QrCode";
import { QrLabelDialog } from "@/components/shared/qr/QrLabelDialog";
import { rupees } from "@/lib/utils";
import type { Product } from "@/types";
import { scanCode, useGenerateCode } from "../api";

export const productLabelText = (p: Product) => ({ title: p.name, subtitle: rupees(p.price_paise) });

/** The product's QR code. Shows it with a print button, or offers to make one. */
export function ProductQrPanel({ product, canEdit }: { product: Product; canEdit: boolean }) {
  const [open, setOpen] = useState(false);
  const gen = useGenerateCode(product.id);
  const code = scanCode(product);
  async function make() {
    try { await gen.mutateAsync(); } catch { return; }
    toast.success("QR code made");
  }
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">QR code</CardTitle></CardHeader>
      <CardContent className="space-y-3">
        {code ? (
          <>
            <div className="flex items-center gap-4"><QrCode value={code} size={110} /><p className="break-all font-mono text-sm" data-testid="product-code">{code}</p></div>
            <Button variant="outline" onClick={() => setOpen(true)}><QrIcon className="mr-2 h-4 w-4" />Print label</Button>
            <QrLabelDialog open={open} onOpenChange={setOpen} value={code} {...productLabelText(product)} />
          </>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">This product has no code yet. Make one to scan it at the counter.</p>
            {canEdit && <LoadingButton isLoading={gen.isPending} onClick={make}>Generate QR code</LoadingButton>}
          </>
        )}
      </CardContent>
    </Card>
  );
}
