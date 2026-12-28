"use client";
import { useState } from "react";
import { Plus } from "lucide-react";
import { useDebounced } from "@/hooks/useDebounced";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PAGE, useSuppliers } from "../api";
import { SupplierDialog } from "./SupplierDialog";
import { SupplierFormDialog } from "./SupplierFormDialog";

/** Suppliers and what the shop owes each of them. */
export function SupplierList() {
  const [q, setQ] = useState("");
  const [due, setDue] = useState(false);
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const list = useSuppliers(useDebounced(q.trim(), 250), due, offset);
  const total = list.data?.total ?? 0;
  return (
    <>
      <div className="mb-4 grid gap-4 sm:grid-cols-2">
        <Card><CardContent className="pt-4"><p className="text-sm text-muted-foreground">To pay (all suppliers)</p><p className="text-2xl font-semibold text-destructive" data-testid="total-payable">{list.data ? rupees(list.data.total_due_paise) : "–"}</p></CardContent></Card>
        <Card><CardContent className="flex h-full flex-col justify-center gap-3 pt-4">
          <div className="flex gap-2"><Input placeholder="Search by name or phone" aria-label="Search suppliers" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} />
            <Button onClick={() => setAdding(true)} data-testid="add-supplier"><Plus className="mr-1 h-4 w-4" />New</Button></div>
          <label className="flex items-center gap-2 text-sm"><Switch checked={due} onCheckedChange={(v) => { setDue(v); setOffset(0); }} />Only suppliers I owe</label>
        </CardContent></Card>
      </div>
      <Card><CardContent className="p-0">
        {!list.data ? <Skeleton className="h-48 w-full" /> : total === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="suppliers-empty">{q || due ? "No supplier matches." : "No suppliers yet. Add the first one."}</p> : (
          <Table data-testid="supplier-table">
            <TableHeader><TableRow><TableHead>Name</TableHead><TableHead>Phone</TableHead><TableHead className="text-right">You owe</TableHead></TableRow></TableHeader>
            <TableBody>
              {list.data.suppliers.map((s) => (
                <TableRow key={s.id} className="cursor-pointer" onClick={() => setOpen(s.id)} data-testid="supplier-row">
                  <TableCell className="font-medium">{s.name}{!s.is_active && <Badge variant="secondary" className="ml-2">Hidden</Badge>}</TableCell>
                  <TableCell>{s.phone || "–"}</TableCell>
                  <TableCell className={`text-right font-medium ${s.balance_paise > 0 ? "text-destructive" : s.balance_paise < 0 ? "text-emerald-600" : ""}`}>{s.balance_paise < 0 ? `${rupees(-s.balance_paise)} advance` : rupees(s.balance_paise)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent></Card>
      {total > PAGE && (
        <div className="mt-3 flex items-center justify-between text-sm text-muted-foreground">
          <span>{offset + 1} to {Math.min(offset + PAGE, total)} of {total}</span>
          <span className="flex gap-2"><Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</Button><Button variant="outline" size="sm" disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>Next</Button></span>
        </div>
      )}
      <SupplierDialog id={open} onClose={() => setOpen(null)} />
      <SupplierFormDialog open={adding} onClose={() => setAdding(false)} onSaved={(s) => setOpen(s.id)} />
    </>
  );
}
