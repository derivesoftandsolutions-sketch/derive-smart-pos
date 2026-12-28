"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useSaveStore, useStore } from "../api";
import { BillPreview } from "./BillPreview";

const MAX_TERMS = 2000;

/** Terms and conditions and the line at the bottom of every bill. */
export function TermsForm() {
  const store = useStore();
  const save = useSaveStore();
  const [terms, setTerms] = useState("");
  const [footer, setFooter] = useState("");
  useEffect(() => { if (store.data) { setTerms(store.data.terms); setFooter(store.data.footer); } }, [store.data]);
  if (!store.data) return <Skeleton className="h-72 w-full max-w-3xl" />;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await save.mutateAsync({ terms, footer }); } catch { return; }
    toast.success("Terms saved");
  }

  return (
    <div className="grid gap-6 xl:grid-cols-5">
      <Card className="xl:col-span-3"><CardContent className="pt-6">
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-2"><Label htmlFor="terms">Terms and conditions</Label>
            <Textarea id="terms" rows={8} value={terms} onChange={(e) => setTerms(e.target.value)} maxLength={MAX_TERMS} placeholder={"1. Goods once sold are not taken back.\n2. Check the pack before leaving the counter."} />
            <p className="text-right text-xs text-muted-foreground">{terms.length} / {MAX_TERMS}</p></div>
          <div className="space-y-2"><Label htmlFor="footer">Line at the bottom of the bill</Label><Input id="footer" value={footer} onChange={(e) => setFooter(e.target.value)} maxLength={200} placeholder="Thank you, visit again" /></div>
          <LoadingButton type="submit" isLoading={save.isPending}>Save terms</LoadingButton>
        </form>
      </CardContent></Card>
      <div className="xl:col-span-2"><BillPreview store={{ ...store.data, terms, footer }} /></div>
    </div>
  );
}
