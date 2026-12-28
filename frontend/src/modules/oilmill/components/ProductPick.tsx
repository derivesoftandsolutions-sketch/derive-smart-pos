"use client";
import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useProducts } from "@/modules/catalog/api";

export interface Picked { id: string; name: string; unit: string }

/** Search the shop's products and choose one. */
export function ProductPick({ label, value, onChange, testId }: { label: string; value: Picked | null; onChange: (p: Picked | null) => void; testId: string }) {
  const [term, setTerm] = useState("");
  const found = useProducts({ q: term, category: "", brand: "", low: false, hidden: false, offset: 0 });
  const items = found.data?.products ?? [];
  return (
    <div className="space-y-2">
      <Label>{label}</Label>
      <Input aria-label={`Search ${label}`} placeholder="Type to search" value={term} onChange={(e) => setTerm(e.target.value)} />
      <Select value={value?.id ?? ""} onValueChange={(id) => { const p = items.find((x) => x.id === id); if (p) onChange({ id: p.id, name: p.name, unit: p.unit }); }}>
        <SelectTrigger data-testid={testId} aria-label={label}><SelectValue placeholder="Choose" /></SelectTrigger>
        <SelectContent>
          {value && !items.some((x) => x.id === value.id) && <SelectItem value={value.id}>{value.name}</SelectItem>}
          {items.map((p) => <SelectItem key={p.id} value={p.id}>{p.name} ({p.unit})</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
}
