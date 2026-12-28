"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { useReturnsSettings, useSaveReturnsSettings } from "../api";

/** How long after a sale items can still be returned. */
export function ReturnsSettings() {
  const { data } = useReturnsSettings();
  const save = useSaveReturnsSettings();
  const [days, setDays] = useState("30");
  useEffect(() => { if (data) setDays(String(data.return_days)); }, [data]);
  if (!data) return <Skeleton className="h-32 w-full max-w-2xl" />;
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await save.mutateAsync({ return_days: Number(days) }); } catch { return; }
    toast.success("Return days saved");
  }
  return (
    <Card className="max-w-2xl">
      <CardHeader><CardTitle className="text-base">Returns</CardTitle><CardDescription>How many days after a sale an item can come back. 0 means no limit.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-2"><Label htmlFor="rdays">Days to accept a return</Label><Input id="rdays" inputMode="numeric" value={days} onChange={(e) => setDays(e.target.value)} /></div>
          <div className="flex items-end"><LoadingButton type="submit" isLoading={save.isPending}>Save</LoadingButton></div>
        </form>
      </CardContent>
    </Card>
  );
}
