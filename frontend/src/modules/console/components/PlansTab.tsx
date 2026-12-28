"use client";
import { useState } from "react";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { type Plan, useConsoleSettings, useCreatePlan, usePlans, useUpdatePlan } from "../api";

function PlanCard({ p, features }: { p: Plan; features: { key: string; label: string }[] }) {
  const save = useUpdatePlan();
  const [name, setName] = useState(p.name);
  const [price, setPrice] = useState(String(p.price_paise / 100));
  const [months, setMonths] = useState(String(p.months));
  const [feats, setFeats] = useState(p.features);
  const toggle = (k: string, on: boolean) => setFeats((f) => (on ? [...f, k] : f.filter((x) => x !== k)));
  function submit(e: React.FormEvent) {
    e.preventDefault();
    const paise = toPaise(price), m = Number(months);
    if (paise === null || !Number.isInteger(m)) return void toast.error("Price and months: numbers.");
    save.mutate({ id: p.id, body: { name, price_paise: paise, months: m, features: feats } }, { onSuccess: () => toast.success("Plan saved") });
  }
  return (
    <Card data-testid="plan-card"><form onSubmit={submit}>
      <CardHeader><CardTitle className="flex items-center gap-2 text-base">{p.name}<Badge variant="outline">{p.code}</Badge><Badge variant="secondary">{p.shops} shops</Badge></CardTitle>
        <CardDescription>{rupees(p.price_paise)} for {p.months} months</CardDescription></CardHeader>
      <CardContent className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="space-y-1.5 sm:col-span-1"><Label htmlFor={`pn${p.id}`}>Name</Label><Input id={`pn${p.id}`} value={name} onChange={(e) => setName(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor={`pp${p.id}`}>Price (₹)</Label><Input id={`pp${p.id}`} inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor={`pm${p.id}`}>Months per purchase</Label><Input id={`pm${p.id}`} inputMode="numeric" value={months} onChange={(e) => setMonths(e.target.value)} /></div>
        </div>
        <div className="grid gap-1.5 sm:grid-cols-2">{features.map((f) => (
          <label key={f.key} className="flex items-center gap-2 text-sm"><Checkbox checked={feats.includes(f.key)} onCheckedChange={(v) => toggle(f.key, v === true)} aria-label={`${f.label} in ${p.name}`} />{f.label}</label>))}</div>
        <div className="flex items-center justify-between"><label className="flex items-center gap-2 text-sm"><Switch checked={p.is_active} onCheckedChange={(on) => save.mutate({ id: p.id, body: { is_active: on } })} aria-label={`${p.name} can be sold`} />Can be sold</label>
          <LoadingButton type="submit" size="sm" isLoading={save.isPending}>Save plan</LoadingButton></div>
      </CardContent></form></Card>
  );
}

/** What each plan costs, how long it lasts and which features it switches on. */
export function PlansTab() {
  const plans = usePlans();
  const settings = useConsoleSettings();
  const create = useCreatePlan();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  if (!plans.data || !settings.data) return <Skeleton className="h-64 w-full" />;
  return (
    <div className="space-y-4" data-testid="console-plans">
      <p className="text-sm text-muted-foreground">Starting prices are ₹0: set yours. Changing a plan changes what every shop on it gets the next time its POS checks in. A plan is hidden, never deleted.</p>
      <div className="grid gap-4 xl:grid-cols-2">{plans.data.map((p) => <PlanCard key={`${p.id}-${p.price_paise}-${p.months}-${p.features.join()}`} p={p} features={settings.data.features} />)}</div>
      <Card className="max-w-xl"><CardHeader><CardTitle className="text-base">Add a plan</CardTitle></CardHeader><CardContent>
        <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); create.mutate({ code, name }, { onSuccess: () => { setCode(""); setName(""); } }); }}>
          <div className="space-y-1.5"><Label htmlFor="npc">Code</Label><Input id="npc" className="w-32" placeholder="gold" value={code} onChange={(e) => setCode(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor="npn">Name</Label><Input id="npn" className="w-44" placeholder="Gold" value={name} onChange={(e) => setName(e.target.value)} /></div>
          <LoadingButton type="submit" isLoading={create.isPending} disabled={!code.trim() || !name.trim()}><Plus className="mr-2 h-4 w-4" />Add</LoadingButton></form></CardContent></Card>
    </div>
  );
}
