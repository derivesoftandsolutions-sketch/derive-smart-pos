"use client";
import { useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, ScanLine, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useScanToCart, type ScanResult } from "../api";

/** Scan mode: a focused box that a hand scanner types into. Each scan goes straight to the bill. */
export function ScanPanel({ onClose }: { onClose: () => void }) {
  const scan = useScanToCart();
  const input = useRef<HTMLInputElement>(null);
  const [status, setStatus] = useState<ScanResult | null>(null);
  useEffect(() => { input.current?.focus(); }, []);

  async function submit(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key !== "Enter") return;
    e.preventDefault();
    const code = e.currentTarget.value;
    e.currentTarget.value = "";
    if (code.trim()) setStatus(await scan(code));
  }

  return (
    <div className="space-y-2 rounded-xl border-2 border-primary/60 bg-primary/5 p-3" data-testid="scan-panel">
      <div className="flex items-center gap-2">
        <ScanLine className="h-4 w-4 animate-pulse text-primary" />
        <p className="flex-1 text-sm font-medium">Ready to scan. Point the scanner at the QR code or barcode.</p>
        <Button size="icon" variant="ghost" className="h-7 w-7" aria-label="Close scan mode" onClick={onClose}><X className="h-4 w-4" /></Button>
      </div>
      <Input ref={input} placeholder="The scanned code appears here" autoComplete="off" onKeyDown={submit} aria-label="Scanned code" />
      {status && (
        <p role="status" className={`flex items-center gap-1.5 text-sm ${status.ok ? "text-emerald-600" : "text-destructive"}`}>
          {status.ok ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}{status.message}
        </p>
      )}
    </div>
  );
}
