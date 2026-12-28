"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useBusiness } from "@/modules/store/api";
import { useCategories } from "@/modules/catalog/api";
import { FIXED, type ExpenseSheet, type FixedKey, useExpenses, useSaveExpenses } from "../api";

const thisMonth = () => new Date().toLocaleDateString("en-CA").slice(0, 7);
const text = (paise: number) => (paise ? String(paise / 100) : "");
const monthName = (m: string) => new Date(m + "-01T00:00:00").toLocaleDateString("en-IN", { month: "long", year: "numeric" });

interface Form {
  fixed: Record<FixedKey, string>; custom: { name: string; amount: string; target: boolean }[]; units: { category_id: string; name: string; rate: string }[];
  targetFixed: Record<FixedKey, boolean>; own: { name: string; amount: string }[];   // what the day's profit should cover
}

const toForm = (s: ExpenseSheet): Form => ({
  fixed: Object.fromEntries(FIXED.map((f) => [f.key, text(s[f.key])])) as Record<FixedKey, string>,
  custom: s.custom.map((c) => ({ name: c.name, amount: text(c.amount_paise), target: s.targets.some((t) => t.source === `custom:${c.name.toLowerCase()}`) })),
  units: s.unit_rates.map((u) => ({ category_id: u.category_id, name: u.name, rate: text(u.rate_paise) })),
  targetFixed: Object.fromEntries(FIXED.map((x) => [x.key, s.targets.some((t) => t.source === x.key)])) as Record<FixedKey, boolean>,
  own: s.targets.filter((t) => t.source === "own").map((t) => ({ name: t.name, amount: text(t.amount_paise) })),
});
const monthDays = (m: string) => new Date(Number(m.slice(0, 4)), Number(m.slice(5, 7)), 0).getDate();

/** The shop's monthly expenses. Entered per month; a month with nothing entered uses the latest earlier month. */
export function ExpensesForm() {
  const biz = useBusiness();
  const [month, setMonth] = useState(thisMonth());
  const q = useExpenses(month);
  const cats = useCategories("all");
  const save = useSaveExpenses();
  const [f, setF] = useState<Form | null>(null);
  useEffect(() => { if (q.data) setF(toForm(q.data.sheet)); }, [q.data]);

  if (q.error instanceof ApiError && q.error.code === "FEATURE_LOCKED") return <Card className="max-w-xl" data-testid="expenses-locked"><CardContent className="pt-6 text-sm">Expenses are not included in your plan. Ask to add them.</CardContent></Card>;
  if (!f) return <Skeleton className="h-96 w-full max-w-3xl" />;

  const money = (s: string) => (s.trim() === "" ? 0 : toPaise(s));
  const monthlyTotal = [...FIXED.map((x) => money(f.fixed[x.key])), ...f.custom.map((c) => money(c.amount))].reduce<number>((a, v) => a + (v ?? 0), 0);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!f) return;
    const bad = (label: string) => void toast.error(`${label}: type an amount like 1500 or 1500.50.`);
    const sheet = { custom: [], unit_rates: [], targets: [] } as unknown as ExpenseSheet;
    for (const x of FIXED) { const v = money(f.fixed[x.key]); if (v === null) return bad(x.label); sheet[x.key] = v; }
    for (const c of f.custom) { const v = money(c.amount); if (v === null) return bad(c.name || "Extra expense"); sheet.custom.push({ name: c.name, amount_paise: v }); }
    for (const u of f.units) { const v = money(u.rate); if (v === null) return bad(u.name || "Unit"); sheet.unit_rates.push({ category_id: u.category_id, name: u.name, rate_paise: v }); }
    for (const x of FIXED) if (f.targetFixed[x.key]) sheet.targets.push({ source: x.key, name: x.label, amount_paise: 0 });
    for (const c of f.custom) if (c.target && c.name.trim()) sheet.targets.push({ source: `custom:${c.name.trim().replace(/\s+/g, " ").toLowerCase()}`, name: c.name, amount_paise: 0 });
    for (const o of f.own) { const v = money(o.amount); if (v === null) return bad(o.name || "Target"); sheet.targets.push({ source: "own", name: o.name, amount_paise: v }); }
    try { await save.mutateAsync({ month, sheet }); } catch { return; }
    toast.success(`Expenses saved for ${monthName(month)}`);
  }
  const setFixed = (k: FixedKey, v: string) => setF({ ...f, fixed: { ...f.fixed, [k]: v } });
  const rowSet = <K extends "custom" | "units">(k: K, i: number, patch: Partial<Form[K][number]>) => setF({ ...f, [k]: f[k].map((r, n) => (n === i ? { ...r, ...patch } : r)) });
  const rowDel = (k: "custom" | "units", i: number) => setF({ ...f, [k]: f[k].filter((_, n) => n !== i) });
  const chosen = new Set(f.units.map((u) => u.category_id));

  return (
    <form onSubmit={submit} className="max-w-3xl space-y-6">
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-2"><Label htmlFor="xmonth">Month</Label><Input id="xmonth" type="month" value={month} max={thisMonth()} onChange={(e) => e.target.value && setMonth(e.target.value)} className="w-44" /></div>
        <p className="pb-2 text-sm text-muted-foreground" data-testid="expense-source">
          {q.data?.saved ? "Saved for this month." : q.data?.source_month ? `Nothing saved for this month yet. Showing ${monthName(q.data.source_month)}; saving makes these this month's amounts.` : "Nothing entered yet."}
        </p>
      </div>

      <Card>
        <CardHeader><CardTitle className="text-base">Monthly expenses</CardTitle><CardDescription>Amounts for the whole month in rupees. The ledger spreads each one over the days of the month.</CardDescription></CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2"><Label htmlFor="x-rent">Shop rent</Label><Input id="x-rent" inputMode="decimal" value={f.fixed.rent} onChange={(e) => setFixed("rent", e.target.value)} placeholder="0" /></div>
          <div className="space-y-2"><Label>{biz.costLabel}</Label>
            <p className="rounded-md border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">Taken from each product's {biz.costWord}. Nothing to type here. <Link href="/admin/products" className="text-primary hover:underline">Open products</Link></p></div>
          {FIXED.filter((x) => x.key !== "rent").map((x) => (
            <div key={x.key} className="space-y-2"><Label htmlFor={`x-${x.key}`}>{x.label}</Label><Input id={`x-${x.key}`} inputMode="decimal" value={f.fixed[x.key]} onChange={(e) => setFixed(x.key, e.target.value)} placeholder="0" /></div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-base">Electricity per unit (for shops that make goods)</CardTitle>
          <CardDescription>If you make what you sell, add a row for each kind of product: its category and the electricity cost for every 1 unit sold, for example Edible Oil 1 ltr ₹10, Shoes ₹50. Leave empty if you only resell.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          {f.units.map((u, i) => (
            <div key={i} className="grid grid-cols-[1fr_9rem_auto] items-end gap-2" data-testid="unit-row">
              <div className="space-y-1"><Label className="text-xs">Unit (category)</Label>
                <Select value={u.category_id} onValueChange={(v) => rowSet("units", i, { category_id: v, name: cats.data?.find((c) => c.id === v)?.name ?? u.name })}>
                  <SelectTrigger className="w-full" aria-label="Unit category"><SelectValue placeholder="Choose category" /></SelectTrigger>
                  <SelectContent>{cats.data?.filter((c) => c.id === u.category_id || !chosen.has(c.id)).map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}</SelectContent>
                </Select></div>
              <div className="space-y-1"><Label className="text-xs">₹ per unit sold</Label><Input aria-label="Electricity per unit" inputMode="decimal" value={u.rate} onChange={(e) => rowSet("units", i, { rate: e.target.value })} placeholder="10" /></div>
              <Button type="button" variant="ghost" size="icon" aria-label="Remove unit" onClick={() => rowDel("units", i)}><Trash2 className="h-4 w-4" /></Button>
            </div>
          ))}
          <Button type="button" variant="outline" size="sm" onClick={() => setF({ ...f, units: [...f.units, { category_id: "", name: "", rate: "" }] })} disabled={f.units.length >= 20} data-testid="add-unit"><Plus className="mr-1 h-4 w-4" />Add unit</Button>
          {cats.data?.length === 0 && <p className="text-xs text-muted-foreground">Add your product categories first (Masters, Category).</p>}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-base">Other expenses</CardTitle><CardDescription>Anything else you pay every month, with your own name: washroom charges, internet, cleaning.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          {f.custom.map((c, i) => (
            <div key={i} className="grid grid-cols-[1fr_9rem_auto] items-end gap-2" data-testid="custom-row">
              <Input aria-label="Expense name" value={c.name} maxLength={40} onChange={(e) => rowSet("custom", i, { name: e.target.value })} placeholder="Washroom charges" />
              <Input aria-label="Expense amount" inputMode="decimal" value={c.amount} onChange={(e) => rowSet("custom", i, { amount: e.target.value })} placeholder="0" />
              <Button type="button" variant="ghost" size="icon" aria-label="Remove expense" onClick={() => rowDel("custom", i)}><Trash2 className="h-4 w-4" /></Button>
            </div>
          ))}
          <Button type="button" variant="outline" size="sm" onClick={() => setF({ ...f, custom: [...f.custom, { name: "", amount: "", target: false }] })} disabled={f.custom.length >= 20} data-testid="add-expense"><Plus className="mr-1 h-4 w-4" />Add expense</Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-base">Daily targets (announced on the dashboard)</CardTitle>
          <CardDescription>Tick what each day's profit should cover. The dashboard and ledger then say "achieved" or how much profit is still needed. A monthly amount is divided by the {monthDays(month)} days of {monthName(month)}. The profit covers them in the order shown.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          {FIXED.map((x) => {
            const v = money(f.fixed[x.key]);
            return (
              <label key={x.key} className="flex items-center gap-3 text-sm">
                <Checkbox checked={f.targetFixed[x.key]} onCheckedChange={(c) => setF({ ...f, targetFixed: { ...f.targetFixed, [x.key]: c === true } })} aria-label={`Target: ${x.label}`} />
                <span className="flex-1">{x.label}</span><PerDay paise={v} days={monthDays(month)} />
              </label>
            );
          })}
          {f.custom.filter((c) => c.name.trim()).map((c) => {
            const i = f.custom.indexOf(c);
            return (
              <label key={`c${i}`} className="flex items-center gap-3 text-sm">
                <Checkbox checked={c.target} onCheckedChange={(v) => rowSet("custom", i, { target: v === true })} aria-label={`Target: ${c.name}`} />
                <span className="flex-1">{c.name}</span><PerDay paise={money(c.amount)} days={monthDays(month)} />
              </label>
            );
          })}
          {f.own.map((o, i) => (
            <div key={`o${i}`} className="grid grid-cols-[1fr_9rem_auto] items-center gap-2" data-testid="own-target-row">
              <Input aria-label="Target name" value={o.name} maxLength={40} placeholder="Shop loan" onChange={(e) => setF({ ...f, own: f.own.map((r, n) => (n === i ? { ...r, name: e.target.value } : r)) })} />
              <Input aria-label="Target monthly amount" inputMode="decimal" value={o.amount} placeholder="100000" onChange={(e) => setF({ ...f, own: f.own.map((r, n) => (n === i ? { ...r, amount: e.target.value } : r)) })} />
              <Button type="button" variant="ghost" size="icon" aria-label="Remove target" onClick={() => setF({ ...f, own: f.own.filter((_, n) => n !== i) })}><Trash2 className="h-4 w-4" /></Button>
              <p className="col-span-3 -mt-1 text-xs text-muted-foreground"><PerDay paise={money(o.amount)} days={monthDays(month)} showMonthly /></p>
            </div>
          ))}
          <Button type="button" variant="outline" size="sm" onClick={() => setF({ ...f, own: [...f.own, { name: "", amount: "" }] })} disabled={f.own.length >= 20} data-testid="add-target"><Plus className="mr-1 h-4 w-4" />Add your own target (loan, EMI, savings)</Button>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center gap-4">
        <LoadingButton type="submit" isLoading={save.isPending}>Save expenses</LoadingButton>
        <p className="text-sm text-muted-foreground">Monthly total <b className="text-foreground" data-testid="expense-total">{rupees(monthlyTotal)}</b>, without per-unit electricity.</p>
      </div>
    </form>
  );
}

/** "= ₹233.33 a day" for a monthly amount; nothing while the amount is empty or wrong. */
function PerDay({ paise, days, showMonthly }: { paise: number | null; days: number; showMonthly?: boolean }) {
  if (!paise) return <span className="text-xs text-muted-foreground">{showMonthly ? "" : "no amount yet"}</span>;
  return <span className="text-xs text-muted-foreground">{showMonthly ? `${rupees(paise)} a month ` : ""}= <b className="text-foreground">{rupees(Math.round(paise / days))}</b> a day</span>;
}
