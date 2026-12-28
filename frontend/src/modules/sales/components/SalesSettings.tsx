"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { useSalesSettings, useSaveSalesSettings } from "../api";

/** How bill numbers look: letters, then the running number. */
export function SalesSettings() {
  const { data } = useSalesSettings();
  const save = useSaveSalesSettings();
  const [prefix, setPrefix] = useState("");
  const [digits, setDigits] = useState("5");
  useEffect(() => { if (data) { setPrefix(data.invoice_prefix); setDigits(String(data.invoice_digits)); } }, [data]);
  if (!data) return <Skeleton className="h-40 w-full max-w-2xl" />;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await save.mutateAsync({ ...(data?.invoice_prefix_shared ? {} : { invoice_prefix: prefix }), invoice_digits: Number(digits) }); } catch { return; }
    toast.success("Bill numbering saved");
  }
  return (
    <Card className="max-w-2xl">
      <CardHeader><CardTitle className="text-base">Bill numbers</CardTitle><CardDescription>The next bill gets <b data-testid="next-number">{data.next_number}</b>. A bill number is at most 16 characters (the GST rule).</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-2"><Label htmlFor="ipre">Letters before the number</Label><Input id="ipre" maxLength={6} value={prefix} onChange={(e) => setPrefix(e.target.value.toUpperCase())} disabled={data.invoice_prefix_shared} />{data.invoice_prefix_shared && <p className="text-xs text-muted-foreground">Set by your Shop code in Shop details.</p>}</div>
          <div className="space-y-2"><Label htmlFor="idig">Digits in the number</Label><Input id="idig" inputMode="numeric" value={digits} onChange={(e) => setDigits(e.target.value)} /></div>
          <div className="flex items-end"><LoadingButton type="submit" isLoading={save.isPending}>Save</LoadingButton></div>
        </form>
      </CardContent>
    </Card>
  );
}
