"use client";
import { useState } from "react";
import { X } from "lucide-react";
import { useDebounced } from "@/hooks/useDebounced";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { useCategories, useProducts } from "@/modules/catalog/api";
import type { Scope } from "../api";

/** Choose what an offer applies to: categories (tick them) or products (search and add). `names` remembers the product names picked. */
export function ScopePicker({ scope, ids, onChange, known }: { scope: Scope; ids: string[]; onChange: (ids: string[]) => void; known?: Record<string, string> }) {
  const cats = useCategories("1");
  const [q, setQ] = useState("");
  const [names, setNames] = useState<Record<string, string>>({});
  const found = useProducts({ q: useDebounced(q.trim(), 200), category: "", brand: "", low: false, hidden: false, offset: 0 });
  if (scope === "all") return null;
  if (scope === "category") return (
    <div className="grid max-h-40 gap-2 overflow-y-auto rounded-md border p-3 sm:grid-cols-2" data-testid="scope-categories">
      {cats.data?.length === 0 && <p className="text-sm text-muted-foreground">No categories yet.</p>}
      {cats.data?.map((c) => (
        <label key={c.id} className="flex items-center gap-2 text-sm"><Checkbox checked={ids.includes(c.id)} aria-label={`Category ${c.name}`}
          onCheckedChange={(v) => onChange(v === true ? [...ids, c.id] : ids.filter((x) => x !== c.id))} />{c.name}</label>
      ))}
    </div>
  );
  return (
    <div className="space-y-2" data-testid="scope-products">
      <div className="relative"><Input placeholder="Search a product to add" aria-label="Search product for the offer" value={q} onChange={(e) => setQ(e.target.value)} />
        {!!q.trim() && found.data && (
          <ul className="absolute z-10 mt-1 max-h-48 w-full divide-y overflow-y-auto rounded-md border bg-popover text-sm shadow">
            {found.data.products.length === 0 && <li className="px-3 py-2 text-muted-foreground">No product found.</li>}
            {found.data.products.slice(0, 8).map((p) => (
              <li key={p.id}><button type="button" className="w-full px-3 py-1.5 text-left hover:bg-muted"
                onClick={() => { if (!ids.includes(p.id)) { onChange([...ids, p.id]); setNames((n) => ({ ...n, [p.id]: p.name })); } setQ(""); }}>{p.name}</button></li>
            ))}
          </ul>)}</div>
      <div className="flex flex-wrap gap-1.5">
        {ids.map((id) => <Badge key={id} variant="secondary" className="gap-1">{names[id] ?? known?.[id] ?? found.data?.products.find((p) => p.id === id)?.name ?? "Product"}
          <button type="button" aria-label="Remove" onClick={() => onChange(ids.filter((x) => x !== id))}><X className="h-3 w-3" /></button></Badge>)}
      </div>
    </div>
  );
}
