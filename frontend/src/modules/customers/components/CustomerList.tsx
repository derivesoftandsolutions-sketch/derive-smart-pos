"use client";
import { useState } from "react";
import { Lock, Plus } from "lucide-react";
import { useDebounced } from "@/hooks/useDebounced";
import { rupees } from "@/lib/utils";
import { useAuth } from "@/store/auth.store";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/shared/PageHeader";
import { CUSTOMER_PAGE, isLocked, useCustomers } from "../api";
import { CustomerDialog } from "./CustomerDialog";
import { CustomerFormDialog } from "./CustomerFormDialog";

/** Customers and what they owe (udhaar). */
export function CustomerList() {
  const [q, setQ] = useState("");
  const [due, setDue] = useState(false);
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const manage = useAuth((s) => s.can("customers.manage"));
  const list = useCustomers({ q: useDebounced(q.trim(), 250), due, offset });
  const total = list.data?.total ?? 0;

  if (isLocked(list.error)) return (
    <>
      <PageHeader title="Customers" description="Who owes you, and how much." />
      <Card className="max-w-xl" data-testid="customers-locked"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Customers and udhaar are not included in your plan. Ask to add them.</p></CardContent></Card>
    </>
  );

  return (
    <>
      <PageHeader title="Customers" description="Who owes you, and how much."><Button onClick={() => setAdding(true)} data-testid="add-customer"><Plus className="mr-2 h-4 w-4" />New customer</Button></PageHeader>
      <div className="mb-4 grid gap-4 sm:grid-cols-2">
        <Card><CardContent className="pt-4"><p className="text-sm text-muted-foreground">To collect (all customers)</p><p className="text-2xl font-semibold text-destructive" data-testid="total-due">{list.data ? rupees(list.data.total_due_paise) : "–"}</p></CardContent></Card>
        <Card><CardContent className="flex h-full flex-col justify-center gap-3 pt-4">
          <Input placeholder="Search by name, mobile or email" aria-label="Search customers" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} />
          <label className="flex items-center gap-2 text-sm"><Switch checked={due} onCheckedChange={(v) => { setDue(v); setOffset(0); }} data-testid="due-only" />Only customers who owe</label>
        </CardContent></Card>
      </div>
      <Card><CardContent className="p-0">
        {!list.data ? <Skeleton className="h-48 w-full" /> : total === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="customers-empty">{q || due ? "No customer matches." : "No customers yet. Add the first one."}</p> : (
          <Table data-testid="customer-table">
            <TableHeader><TableRow><TableHead>Name</TableHead><TableHead>Phone</TableHead><TableHead className="text-right">Limit</TableHead><TableHead className="text-right">Owes</TableHead></TableRow></TableHeader>
            <TableBody>
              {list.data.customers.map((c) => (
                <TableRow key={c.id} className="cursor-pointer" onClick={() => setOpen(c.id)} data-testid="customer-row">
                  <TableCell className="font-medium">{c.name}{!c.is_active && <Badge variant="secondary" className="ml-2">Hidden</Badge>}</TableCell>
                  <TableCell>{c.phone || "–"}</TableCell>
                  <TableCell className="text-right">{c.credit_limit_paise ? rupees(c.credit_limit_paise) : "–"}</TableCell>
                  <TableCell className={`text-right font-medium ${c.balance_paise > 0 ? "text-destructive" : c.balance_paise < 0 ? "text-emerald-600" : ""}`}>{c.balance_paise < 0 ? `${rupees(-c.balance_paise)} advance` : rupees(c.balance_paise)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent></Card>
      {total > CUSTOMER_PAGE && (
        <div className="mt-3 flex items-center justify-between text-sm text-muted-foreground">
          <span>{offset + 1} to {Math.min(offset + CUSTOMER_PAGE, total)} of {total}</span>
          <span className="flex gap-2"><Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - CUSTOMER_PAGE))}>Previous</Button><Button variant="outline" size="sm" disabled={offset + CUSTOMER_PAGE >= total} onClick={() => setOffset(offset + CUSTOMER_PAGE)}>Next</Button></span>
        </div>
      )}
      <CustomerDialog id={open} onClose={() => setOpen(null)} />
      <CustomerFormDialog open={adding} onClose={() => setAdding(false)} canSetLimit={manage} onSaved={(c) => setOpen(c.id)} />
    </>
  );
}
