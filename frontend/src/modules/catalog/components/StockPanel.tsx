"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { Product } from "@/types";
import { useAdjustStock, useMovements } from "../api";

const REASONS = [
  { value: "purchase", label: "Purchase (stock in)" }, { value: "production", label: "Production (made in the shop)" }, { value: "return", label: "Customer return" },
  { value: "damage", label: "Damage or loss" }, { value: "correction", label: "Correction after counting" },
];

export function StockPanel({ product }: { product: Product }) {
  const [change, setChange] = useState("");
  const [reason, setReason] = useState("purchase");
  const [note, setNote] = useState("");
  const adjust = useAdjustStock(product.id);
  const moves = useMovements(product.id);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { await adjust.mutateAsync({ change, reason, note }); } catch { return; }
    toast.success("Stock updated");
    setChange(""); setNote("");
    void moves.refetch();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Stock: {product.stock} {product.unit}</CardTitle>
        <CardDescription>Type + to add or − to remove. Every change is kept in the history.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <form onSubmit={submit} className="space-y-3">
          <div className="space-y-1"><Label htmlFor="chg">Change ({product.unit})</Label><Input id="chg" inputMode="decimal" placeholder="+10 or -2" value={change} onChange={(e) => setChange(e.target.value)} required /></div>
          <div className="space-y-1"><Label htmlFor="why">Reason</Label>
            <Select value={reason} onValueChange={setReason}><SelectTrigger id="why" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent>{REASONS.map((r) => <SelectItem key={r.value} value={r.value}>{r.label}</SelectItem>)}</SelectContent></Select></div>
          <div className="space-y-1"><Label htmlFor="note">Note (optional)</Label><Input id="note" value={note} onChange={(e) => setNote(e.target.value)} maxLength={200} /></div>
          <LoadingButton type="submit" isLoading={adjust.isPending}>Update stock</LoadingButton>
        </form>
        <Table>
          <TableHeader><TableRow><TableHead>When</TableHead><TableHead className="text-right">Change</TableHead><TableHead className="text-right">Balance</TableHead><TableHead>Why</TableHead></TableRow></TableHeader>
          <TableBody>
            {moves.data?.map((m) => (
              <TableRow key={m.id}>
                <TableCell className="whitespace-nowrap text-xs">{new Date(m.at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}</TableCell>
                <TableCell className="text-right">{m.change.startsWith("-") ? m.change : `+${m.change}`}</TableCell><TableCell className="text-right">{m.balance}</TableCell>
                <TableCell className="whitespace-normal text-xs capitalize">{m.reason.replace("_", " ")}{m.note ? ` · ${m.note}` : ""}</TableCell>
              </TableRow>
            ))}
            {moves.data?.length === 0 && <TableRow><TableCell colSpan={4} className="text-center text-muted-foreground">No changes yet.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
