"use client";
import { useState } from "react";
import { Mail, Phone, Search, UserPlus, X } from "lucide-react";
import { useDebounced } from "@/hooks/useDebounced";
import { rupees } from "@/lib/utils";
import { useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type Customer, useCustomers } from "../api";
import { CustomerFormDialog } from "./CustomerFormDialog";

/** Choose who a bill is for: search by name, mobile or email, or add a new customer on the spot (it is saved for next time). */
export function CustomerPicker({ value, onChange }: { value: Customer | null; onChange: (c: Customer | null) => void }) {
  const [q, setQ] = useState("");
  const [adding, setAdding] = useState(false);
  const manage = useAuth((s) => s.can("customers.manage"));
  const term = useDebounced(q.trim(), 200);
  const found = useCustomers({ q: term, due: false, limit: 5 }, !value);

  if (value) return (
    <div className="flex items-center justify-between gap-2 rounded-lg border bg-muted/40 px-3 py-2 text-sm" data-testid="picked-customer">
      <span className="min-w-0"><b className="block truncate">{value.name}</b>
        <span className="flex flex-wrap items-center gap-x-3 text-xs text-muted-foreground">
          {value.phone && <span className="inline-flex items-center gap-1"><Phone className="h-3 w-3" />{value.phone}</span>}
          {value.email && <span className="inline-flex items-center gap-1"><Mail className="h-3 w-3" />{value.email}</span>}
        </span>
        <span className="text-xs text-muted-foreground">Owes {rupees(Math.max(0, value.balance_paise))}{value.credit_limit_paise ? ` · limit ${rupees(value.credit_limit_paise)}` : ""}</span></span>
      <Button type="button" variant="ghost" size="icon" aria-label="Change customer" onClick={() => onChange(null)}><X className="h-4 w-4" /></Button>
    </div>
  );
  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input className="h-9 pl-9" placeholder="Name, mobile or email" aria-label="Search customer" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <Button type="button" variant="outline" size="sm" className="h-9 shrink-0" onClick={() => setAdding(true)} data-testid="new-customer"><UserPlus className="mr-1 h-4 w-4" />New</Button>
      </div>
      {!!term && found.data && (found.data.customers.length === 0
        ? <p className="text-xs text-muted-foreground">No customer found. Use New to add and save one.</p>
        : <ul className="divide-y rounded-lg border text-sm" data-testid="customer-matches">
          {found.data.customers.map((c) => (
            <li key={c.id}><button type="button" className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left hover:bg-muted" onClick={() => { onChange(c); setQ(""); }}>
              <span className="min-w-0"><span className="block truncate font-medium">{c.name}</span><span className="block truncate text-xs text-muted-foreground">{[c.phone, c.email].filter(Boolean).join(" · ") || "no contact saved"}</span></span>
              {c.balance_paise > 0 && <span className="shrink-0 text-xs text-destructive">owes {rupees(c.balance_paise)}</span>}</button></li>
          ))}
        </ul>)}
      <CustomerFormDialog open={adding} onClose={() => setAdding(false)} canSetLimit={manage} onSaved={(c) => onChange(c)} />
    </div>
  );
}
