"use client";
import { useState } from "react";
import { useDebounced } from "@/hooks/useDebounced";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PAGE, usePurchases } from "../api";
import { PurchaseDialog } from "./PurchaseDialog";

export function PurchaseList() {
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const list = usePurchases(useDebounced(q.trim(), 250), offset);
  const total = list.data?.total ?? 0;
  return (
    <>
      <Input className="mb-4 max-w-sm" placeholder="Search by number, bill no. or supplier" aria-label="Search purchases" value={q} onChange={(e) => { setQ(e.target.value); setOffset(0); }} />
      <Card><CardContent className="p-0">
        {!list.data ? <Skeleton className="h-48 w-full" /> : total === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="purchases-empty">{q ? "No purchase matches." : "No purchases yet. Use New purchase to add stock you bought."}</p> : (
          <Table data-testid="purchase-table">
            <TableHeader><TableRow><TableHead>No.</TableHead><TableHead>Date</TableHead><TableHead>Supplier</TableHead><TableHead className="text-right">Total</TableHead><TableHead className="text-right">Due</TableHead></TableRow></TableHeader>
            <TableBody>{list.data.purchases.map((p) => (
              <TableRow key={p.id} className="cursor-pointer" onClick={() => setOpen(p.id)} data-testid="purchase-row">
                <TableCell className="font-medium">{p.number}{p.kind === "production" && <Badge variant="secondary" className="ml-2">Production</Badge>}{p.status === "cancelled" && <Badge variant="destructive" className="ml-2">Cancelled</Badge>}</TableCell>
                <TableCell>{p.date}</TableCell><TableCell>{p.kind === "production" ? "Made in the shop" : p.supplier_name || "–"}</TableCell>
                <TableCell className="text-right">{rupees(p.total_paise)}</TableCell>
                <TableCell className={`text-right ${p.due_paise > 0 && p.status === "active" ? "text-destructive" : ""}`}>{rupees(p.due_paise)}</TableCell>
              </TableRow>))}</TableBody>
          </Table>)}
      </CardContent></Card>
      {total > PAGE && (
        <div className="mt-3 flex items-center justify-between text-sm text-muted-foreground">
          <span>{offset + 1} to {Math.min(offset + PAGE, total)} of {total}</span>
          <span className="flex gap-2"><Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</Button><Button variant="outline" size="sm" disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>Next</Button></span>
        </div>)}
      <PurchaseDialog id={open} onClose={() => setOpen(null)} />
    </>
  );
}
