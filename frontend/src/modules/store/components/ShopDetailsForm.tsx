"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { type Store, useGstStates, useSaveStore, useStore } from "../api";
import { BillPreview } from "./BillPreview";

const NONE = "none";
const FIELDS = ["name", "code_prefix", "address", "city", "state_code", "pincode", "phone", "email", "gstin", "upi_id", "business_type"] as const;
type Values = Record<(typeof FIELDS)[number], string>;

/** Shop name, address, contacts and GSTIN: what the bill header says. */
export function ShopDetailsForm() {
  const store = useStore();
  const states = useGstStates();
  const save = useSaveStore();
  const [v, setV] = useState<Values | null>(null);

  useEffect(() => { if (store.data) setV(Object.fromEntries(FIELDS.map((f) => [f, store.data[f]])) as Values); }, [store.data]);
  if (!v || !store.data) return <Skeleton className="h-96 w-full max-w-3xl" />;
  const set = (k: keyof Values, value: string) => setV((cur) => (cur ? { ...cur, [k]: value } : cur));
  const stateName = states.data?.find((s) => s.code === v.state_code)?.name ?? "";

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await save.mutateAsync(v as Partial<Store>); } catch { return; } // the error toast was shown by the hook
    toast.success("Shop details saved");
  }

  return (
    <div className="grid gap-6 xl:grid-cols-5">
      <Card className="xl:col-span-3"><CardContent className="pt-6">
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2 sm:col-span-2"><Label>What does your business do?</Label>
            <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Business type">
              {([["reseller", "Reseller", "You buy goods from suppliers and sell them. Profit = selling price - purchase price."], ["manufacturer", "Manufacturer", "You make the goods yourself. Profit = selling price - production cost."]] as const).map(([k, t, d]) => (
                <button key={k} type="button" role="radio" aria-checked={v.business_type === k} onClick={() => set("business_type", k)} data-testid={`type-${k}`}
                  className={`rounded-lg border p-3 text-left transition-all ${v.business_type === k ? "border-primary bg-primary/5 shadow-[0_0_0_3px_hsl(var(--primary)/0.15)]" : "hover:bg-muted"}`}>
                  <span className="block text-sm font-semibold">{t}</span><span className="block text-xs text-muted-foreground">{d}</span></button>))}
            </div></div>
          <div className="space-y-2 sm:col-span-2"><Label htmlFor="sname">Shop name</Label><Input id="sname" value={v.name} onChange={(e) => set("name", e.target.value)} maxLength={80} /></div>
          <div className="space-y-2 sm:col-span-2"><Label htmlFor="scode">Shop code (2 to 6 letters)</Label><Input id="scode" className="max-w-40" maxLength={6} value={v.code_prefix} onChange={(e) => set("code_prefix", e.target.value.toUpperCase().replace(/[^A-Z]/g, ""))} placeholder="RS" />
            <p className="text-xs text-muted-foreground">Starts every product code and every bill number: <b data-testid="code-sample">{v.code_prefix || "RS"}0001</b> for a product, <b>{v.code_prefix || "RS"}00001</b> for a bill.</p></div>
          <div className="space-y-2 sm:col-span-2"><Label htmlFor="saddr">Address</Label><Textarea id="saddr" rows={3} value={v.address} onChange={(e) => set("address", e.target.value)} maxLength={300} /></div>
          <div className="space-y-2"><Label htmlFor="scity">City</Label><Input id="scity" value={v.city} onChange={(e) => set("city", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="spin">Pincode</Label><Input id="spin" inputMode="numeric" maxLength={6} value={v.pincode} onChange={(e) => set("pincode", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="sstate">State</Label>
            <Select value={v.state_code || NONE} onValueChange={(x) => set("state_code", x === NONE ? "" : x)}>
              <SelectTrigger id="sstate" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value={NONE}>Not chosen</SelectItem>{states.data?.map((s) => <SelectItem key={s.code} value={s.code}>{s.name} ({s.code})</SelectItem>)}</SelectContent>
            </Select></div>
          <div className="space-y-2"><Label htmlFor="sgst">GSTIN (optional)</Label><Input id="sgst" maxLength={15} value={v.gstin} onChange={(e) => set("gstin", e.target.value.toUpperCase())} placeholder="15 characters" />
            <p className="text-xs text-muted-foreground">The first two digits set the state.</p></div>
          <div className="space-y-2"><Label htmlFor="sphone">Phone</Label><Input id="sphone" inputMode="tel" value={v.phone} onChange={(e) => set("phone", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="semail">Email (optional)</Label><Input id="semail" type="email" value={v.email} onChange={(e) => set("email", e.target.value)} /></div>
          <div className="space-y-2 sm:col-span-2"><Label htmlFor="supi">UPI id (optional)</Label><Input id="supi" value={v.upi_id} onChange={(e) => set("upi_id", e.target.value)} placeholder="shopname@bank" />
            <p className="text-xs text-muted-foreground">Used for the payment QR on the bill.</p></div>
          <div className="sm:col-span-2"><LoadingButton type="submit" isLoading={save.isPending}>Save shop details</LoadingButton></div>
        </form>
      </CardContent></Card>
      <div className="xl:col-span-2"><BillPreview store={{ ...store.data, ...v, state_name: stateName }} /></div>
    </div>
  );
}
