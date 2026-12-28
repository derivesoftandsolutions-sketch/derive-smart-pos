"use client";
import { useState } from "react";
import { Download, Printer } from "lucide-react";
import { qrPng } from "@/lib/qr";
import { downloadDataUrl, printHtml } from "@/lib/printHtml";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { QrCode } from "./QrCode";
import { LABEL_SIZES, labelHtml } from "./qrLabel";

interface Props { open: boolean; onOpenChange: (open: boolean) => void; value: string; title: string; subtitle?: string }

/** Preview, download and print labels for any QR value. Used for products now; any module can open it with its own text. */
export function QrLabelDialog({ open, onOpenChange, value, title, subtitle = "" }: Props) {
  const [copies, setCopies] = useState("1");
  const [sizeId, setSizeId] = useState(LABEL_SIZES[0].id);
  const size = LABEL_SIZES.find((s) => s.id === sizeId) ?? LABEL_SIZES[0];
  const count = Math.max(1, Math.min(200, Number.parseInt(copies, 10) || 1));

  async function print() {
    printHtml(await labelHtml(value, title, subtitle, size, count), `Label ${value}`);
  }
  async function download() {
    downloadDataUrl(await qrPng(value, 600), `qr-${value}.png`);
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader><DialogTitle>QR label</DialogTitle><DialogDescription>Stick it on the pack. A scanner reads it as the code below.</DialogDescription></DialogHeader>
        <div className="flex items-center gap-4 rounded-lg border p-4">
          <QrCode value={value} size={120} />
          <div className="min-w-0">
            <p className="font-medium leading-tight">{title}</p>
            {subtitle && <p className="text-sm">{subtitle}</p>}
            <p className="mt-1 break-all font-mono text-xs text-muted-foreground" data-testid="qr-value">{value}</p>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1"><Label htmlFor="copies">Labels to print</Label><Input id="copies" inputMode="numeric" value={copies} onChange={(e) => setCopies(e.target.value)} /></div>
          <div className="space-y-1"><Label htmlFor="lsize">Label size</Label>
            <Select value={sizeId} onValueChange={setSizeId}><SelectTrigger id="lsize" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>{LABEL_SIZES.map((s) => <SelectItem key={s.id} value={s.id}>{s.label}</SelectItem>)}</SelectContent></Select></div>
        </div>
        <div className="flex gap-2">
          <Button onClick={print}><Printer className="mr-2 h-4 w-4" />Print {count} label{count > 1 ? "s" : ""}</Button>
          <Button variant="outline" onClick={download}><Download className="mr-2 h-4 w-4" />Download PNG</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
