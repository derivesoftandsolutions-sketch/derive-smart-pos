"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { useCatalogSettings, useUpdateCatalogSettings } from "../api";

/** Shop-wide product settings: how item codes are made, the scan-code prefix and stock rules. */
export function CatalogSettings() {
  const { data } = useCatalogSettings();
  const save = useUpdateCatalogSettings();
  const [auto, setAuto] = useState(true);
  const [prefix, setPrefix] = useState("");
  const [digits, setDigits] = useState("4");
  const [barcodePrefix, setBarcodePrefix] = useState("");
  const [low, setLow] = useState("");
  const [negative, setNegative] = useState(false);

  useEffect(() => {
    if (!data) return;
    setAuto(data.item_code_auto); setPrefix(data.item_code_prefix); setDigits(String(data.item_code_digits));
    setBarcodePrefix(data.barcode_prefix); setLow(String(data.low_stock_default)); setNegative(data.allow_negative_stock);
  }, [data]);

  const n = Math.max(1, Math.min(8, Number.parseInt(digits, 10) || 1));
  const example = `${prefix.toUpperCase()}${"1".padStart(n, "0")}`;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await save.mutateAsync({ item_code_auto: auto, ...(data?.item_code_prefix_shared ? {} : { item_code_prefix: prefix }), item_code_digits: Number(digits), barcode_prefix: barcodePrefix, low_stock_default: Number(low), allow_negative_stock: negative });
    } catch { return; }
    toast.success("Settings saved");
  }

  if (!data) return <Skeleton className="h-64 w-full max-w-2xl" />;
  return (
    <form onSubmit={submit} className="max-w-2xl space-y-6">
      <Card>
        <CardHeader><CardTitle className="text-base">Item codes</CardTitle><CardDescription>New products get the next code by themselves, like RS0001, RS0002.</CardDescription></CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="flex items-center gap-2 sm:col-span-2"><Switch id="auto" checked={auto} onCheckedChange={setAuto} /><Label htmlFor="auto">Make item codes automatically</Label></div>
          <div className="space-y-2"><Label htmlFor="prefix">Letters before the number</Label><Input id="prefix" maxLength={6} value={prefix} onChange={(e) => setPrefix(e.target.value.toUpperCase())} disabled={!auto || data.item_code_prefix_shared} placeholder="RS" />{data.item_code_prefix_shared && <p className="text-xs text-muted-foreground">Set by your Shop code in Shop details.</p>}</div>
          <div className="space-y-2"><Label htmlFor="digits">Digits in the number</Label><Input id="digits" inputMode="numeric" value={digits} onChange={(e) => setDigits(e.target.value)} disabled={!auto} /></div>
          <p className="text-sm text-muted-foreground sm:col-span-2">Looks like <b data-testid="code-example">{example}</b>. The next product gets <b data-testid="code-next">{data.next_item_code}</b>.</p>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="text-base">Scan codes and stock</CardTitle></CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2"><Label htmlFor="bprefix">QR code prefix</Label><Input id="bprefix" maxLength={6} value={barcodePrefix} onChange={(e) => setBarcodePrefix(e.target.value.toUpperCase())} /></div>
          <div className="space-y-2"><Label htmlFor="low">Low-stock level (all products)</Label><Input id="low" inputMode="numeric" value={low} onChange={(e) => setLow(e.target.value)} /></div>
          <div className="flex items-center gap-2 sm:col-span-2"><Switch id="neg" checked={negative} onCheckedChange={setNegative} /><Label htmlFor="neg">Allow selling below zero stock</Label></div>
        </CardContent>
      </Card>
      <LoadingButton type="submit" isLoading={save.isPending}>Save settings</LoadingButton>
    </form>
  );
}
