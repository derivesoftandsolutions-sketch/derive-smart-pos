"use client";
import { useEffect, useState } from "react";
import { Lock } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { useLoyaltySettings, useSaveLoyaltySettings } from "../api";

/** The shop's points rules: how many points a bill earns, what a point is worth, and how much of a bill points may pay. */
export function LoyaltySettingsCard() {
  const { data } = useLoyaltySettings();
  const save = useSaveLoyaltySettings();
  const [v, setV] = useState({ earn: "1", value: "1", min: "50", share: "50" });
  useEffect(() => { if (data) setV({ earn: String(data.earn_per_100), value: String(data.point_value_paise / 100), min: String(data.min_redeem), share: String(data.max_redeem_bp / 100) }); }, [data]);
  if (!data) return <Skeleton className="h-64 w-full max-w-2xl" />;
  if (!data.allowed) return <Card className="max-w-xl"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Loyalty points are not included in your plan. Ask to add them.</p></CardContent></Card>;
  const set = (k: keyof typeof v, x: string) => setV((c) => ({ ...c, [k]: x }));
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const value = toPaise(v.value), earn = Number(v.earn), min = Number(v.min), share = Number(v.share);
    if (value === null || value < 1) return void toast.error("Value of one point: an amount in rupees like 1 or 0.50.");
    if (![earn, min].every(Number.isInteger) || earn < 0 || min < 0) return void toast.error("Points: whole numbers.");
    if (!(share >= 1 && share <= 100)) return void toast.error("Share of the bill: a number from 1 to 100.");
    try { await save.mutateAsync({ earn_per_100: earn, point_value_paise: value, min_redeem: min, max_redeem_bp: Math.round(share * 100) }); } catch { return; }
    toast.success("Saved");
  }
  return (
    <Card className="max-w-2xl" data-testid="loyalty-settings">
      <CardHeader><CardTitle className="text-base">Loyalty points</CardTitle><CardDescription>Customers earn points on every bill that has a customer, and can use them as a discount on a later bill.</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-center justify-between gap-3 rounded-md border p-3">
          <div><Label htmlFor="lyon">Give loyalty points</Label><p className="text-xs text-muted-foreground">Off by default. Bills made while it is off earn nothing.</p></div>
          <Switch id="lyon" checked={data.enabled} disabled={save.isPending} onCheckedChange={(on) => save.mutate({ enabled: on })} />
        </div>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2"><Label htmlFor="lyearn">Points earned for every ₹100 of the bill</Label><Input id="lyearn" inputMode="numeric" value={v.earn} onChange={(e) => set("earn", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="lyval">One point is worth (₹)</Label><Input id="lyval" inputMode="decimal" value={v.value} onChange={(e) => set("value", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="lymin">Smallest number of points to use</Label><Input id="lymin" inputMode="numeric" value={v.min} onChange={(e) => set("min", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="lyshare">Most of a bill points may pay (%)</Label><Input id="lyshare" inputMode="decimal" value={v.share} onChange={(e) => set("share", e.target.value)} /></div>
          <p className="text-xs text-muted-foreground sm:col-span-2">Example: a ₹1,500 bill earns {Math.floor((150000 * (Number(v.earn) || 0)) / 10000)} points, worth {rupees(Math.floor((150000 * (Number(v.earn) || 0)) / 10000) * (toPaise(v.value) ?? 0))} on a later bill.</p>
          <div className="sm:col-span-2"><LoadingButton type="submit" isLoading={save.isPending}>Save rules</LoadingButton></div>
        </form>
      </CardContent>
    </Card>
  );
}
