"use client";
import { Lock } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { usePosOptions, useSavePosOptions, type PosOptions } from "../api";

const ROWS: { key: keyof PosOptions; title: string; text: string }[] = [
  { key: "pos_scan", title: "Scanner", text: "Add products to the bill by scanning a QR code or barcode." },
  { key: "pos_image_view", title: "Picture view", text: "Show products as picture cards, next to the list view." },
];

/** On/off choices for the billing screen. An option the plan does not include is shown, switched off and locked. */
export function PosOptionsForm() {
  const options = usePosOptions();
  const save = useSavePosOptions();
  if (!options.data) return <Skeleton className="h-48 w-full max-w-2xl" />;

  async function toggle(key: keyof PosOptions, value: boolean) {
    try { await save.mutateAsync({ [key]: value }); } catch { return; }
    toast.success(value ? "Turned on" : "Turned off");
  }

  return (
    <Card className="max-w-2xl">
      <CardHeader><CardTitle className="text-base">Billing screen</CardTitle><CardDescription>Choose what your cashiers see on the POS screen.</CardDescription></CardHeader>
      <CardContent className="divide-y">
        {ROWS.map((r) => {
          const o = options.data[r.key];
          return (
            <div key={r.key} className="flex items-center justify-between gap-4 py-3 first:pt-0 last:pb-0">
              <div className="space-y-0.5">
                <Label htmlFor={r.key} className="flex items-center gap-2">{r.title}{!o.allowed && <Badge variant="secondary" className="gap-1"><Lock className="h-3 w-3" />Not in your plan</Badge>}</Label>
                <p className="text-sm text-muted-foreground">{r.text}</p>
              </div>
              <Switch id={r.key} checked={o.enabled} disabled={!o.allowed || save.isPending} onCheckedChange={(v) => toggle(r.key, v)} />
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
