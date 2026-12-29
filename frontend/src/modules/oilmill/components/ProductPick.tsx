"use client";
import { useState } from "react";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useProducts } from "@/modules/catalog/api";

export interface Picked { id: string; name: string; unit: string }

/** Search the shop's products and tap one. The matches are always listed under the search box (no hidden drop-down). */
export function ProductPick({ label, value, onChange, testId }: { label: string; value: Picked | null; onChange: (p: Picked | null) => void; testId: string }) {
  const [term, setTerm] = useState("");
  const found = useProducts({ q: term, category: "", brand: "", low: false, hidden: false, offset: 0 });
  const items = found.data?.products ?? [];
  return (
    <div className="space-y-2" data-testid={testId}>
      <Label>{label}</Label>
      {value && <p className="flex items-center gap-1 text-sm font-medium text-emerald-700 dark:text-emerald-400" data-testid={`${testId}-chosen`}><Check className="h-4 w-4" />{value.name} ({value.unit})</p>}
      <Input aria-label={`Search ${label}`} placeholder="Type to search your products" value={term} onChange={(e) => setTerm(e.target.value)} />
      <div role="listbox" aria-label={label} className="max-h-40 overflow-y-auto rounded-md border">
        {found.isLoading ? <p className="p-3 text-sm text-muted-foreground">Loading…</p>
          : found.isError ? <p className="p-3 text-sm text-destructive">Could not load the products.</p>
          : items.length === 0 ? <p className="p-3 text-sm text-muted-foreground">No product matches. Add it under Products first.</p>
          : items.map((p) => (
            <button key={p.id} type="button" role="option" aria-selected={value?.id === p.id} onClick={() => onChange({ id: p.id, name: p.name, unit: p.unit })}
              className={cn("flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-muted", value?.id === p.id && "bg-muted font-medium")}>
              <span>{p.name}</span><span className="text-xs text-muted-foreground">{p.unit}</span>
            </button>))}
      </div>
    </div>
  );
}
