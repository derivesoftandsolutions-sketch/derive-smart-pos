"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { useSaveShiftsSettings, useShiftsSettings } from "../api";

/** How big a difference in the drawer can be closed without writing a note. */
export function ShiftsSettings() {
  const { data } = useShiftsSettings();
  const save = useSaveShiftsSettings();
  const [text, setText] = useState("0");
  useEffect(() => { if (data) setText(String(data.note_over_paise / 100)); }, [data]);
  if (!data) return <Skeleton className="h-32 w-full max-w-2xl" />;
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const paise = toPaise(text);
    if (paise === null) { toast.error("Enter an amount in rupees."); return; }
    try { await save.mutateAsync({ note_over_paise: paise }); } catch { return; }
    toast.success("Saved");
  }
  return (
    <Card className="max-w-2xl">
      <CardHeader><CardTitle className="text-base">Cash drawer</CardTitle><CardDescription>A cashier must write a note when the count differs by more than this many rupees. 0 means every difference needs a note (maximum 100).</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-center justify-between gap-3 rounded-md border p-3">
          <div><Label htmlFor="reqshift">Bill only with an open shift</Label><p className="text-xs text-muted-foreground">Everyone who bills, owner included, must start their shift (with a cash float) first. Off by default.</p></div>
          <Switch id="reqshift" checked={data.require_shift} disabled={save.isPending} onCheckedChange={(v) => save.mutate({ require_shift: v })} />
        </div>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-2"><Label htmlFor="tol">Difference without a note (₹)</Label><Input id="tol" inputMode="decimal" value={text} onChange={(e) => setText(e.target.value)} /></div>
          <div className="flex items-end"><LoadingButton type="submit" isLoading={save.isPending}>Save</LoadingButton></div>
        </form>
      </CardContent>
    </Card>
  );
}
