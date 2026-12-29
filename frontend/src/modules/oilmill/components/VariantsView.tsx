"use client";
import { useState } from "react";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { rupees } from "@/lib/utils";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { showQty, useOilSettings } from "../api";
import { type Fill, type Variant, useFillAction, useFills, useVariants } from "../packApi";
import { FillDialog } from "./FillDialog";
import { VariantDialog } from "./VariantDialog";

export function VariantsView() {
  const s = useOilSettings();
  const list = useVariants(false);
  const fills = useFills();
  const cancel = useFillAction();
  const [edit, setEdit] = useState<{ row: Variant | null } | null>(null);
  const [fill, setFill] = useState<Variant | null>(null);
  const [ask, setAsk] = useState<Fill | null>(null);
  if (s.data && (!s.data.allowed || !s.data.enabled)) return <p className="text-sm text-muted-foreground">Switch the oil mill on from the Batches page first.</p>;
  const rows = list.data?.items ?? [];
  return (
    <div className="space-y-4" data-testid="variants">
      <div className="flex justify-end"><Button onClick={() => setEdit({ row: null })} data-testid="new-variant"><Plus className="mr-2 h-4 w-4" />New pack size</Button></div>
      <Card><CardContent className="p-0">
        {!list.data ? <Skeleton className="h-32 w-full" /> : rows.length === 0 ? <p className="p-6 text-sm text-muted-foreground">No pack sizes yet.</p> : (
          <Table data-testid="variant-table"><TableHeader><TableRow><TableHead>Pack</TableHead><TableHead>Bulk oil</TableHead><TableHead className="text-right">In stock</TableHead><TableHead className="text-right">Cost</TableHead><TableHead className="text-right">Suggested</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>{rows.map((v) => (
              <TableRow key={v.id}>
                <TableCell>{v.label}<div className="text-xs text-muted-foreground">{v.pack.name}{v.material && ` · ${v.material.name}`}</div></TableCell>
                <TableCell>{v.oil.name}<div className="text-xs text-muted-foreground">{showQty(v.size_milli)} {v.oil.unit} a pack</div></TableCell>
                <TableCell className="text-right tabular-nums">{showQty(v.pack.stock_milli)}</TableCell>
                <TableCell className="text-right">{rupees(v.cost_paise)}</TableCell><TableCell className="text-right">{rupees(v.suggested_paise)}<div className="text-xs text-muted-foreground">sells {rupees(v.pack.price_paise)}</div></TableCell>
                <TableCell className="space-x-1 text-right"><Button size="sm" onClick={() => setFill(v)}>Fill</Button><Button size="sm" variant="outline" onClick={() => setEdit({ row: v })}>Edit</Button></TableCell></TableRow>))}</TableBody></Table>)}
      </CardContent></Card>
      <Card><CardHeader><CardTitle className="text-base">Recent filling</CardTitle></CardHeader><CardContent className="p-0">
        {(fills.data?.items ?? []).length === 0 ? <p className="p-6 pt-0 text-sm text-muted-foreground">Nothing filled yet.</p> : (
          <Table data-testid="fill-table"><TableBody>{(fills.data?.items ?? []).map((f) => (
            <TableRow key={f.id} className={f.state === "cancelled" ? "opacity-60" : ""}>
              <TableCell><span className="font-mono">{f.number}</span>{f.state === "cancelled" && <Badge variant="secondary" className="ml-2">Cancelled</Badge>}<div className="text-xs text-muted-foreground">{new Date(f.at).toLocaleDateString("en-IN")}{f.batch && ` · batch ${f.batch}`}</div></TableCell>
              <TableCell>{f.variant.label}</TableCell><TableCell className="text-right tabular-nums">{f.packs} packs</TableCell><TableCell className="text-right">{rupees(f.pack_cost_paise)} each</TableCell>
              <TableCell className="text-right">{f.state === "active" && <Button size="sm" variant="outline" onClick={() => setAsk(f)}>Cancel</Button>}</TableCell></TableRow>))}</TableBody></Table>)}
      </CardContent></Card>
      <VariantDialog open={!!edit} row={edit?.row ?? null} onClose={() => setEdit(null)} />
      <FillDialog variant={fill} onClose={() => setFill(null)} />
      <AlertDialog open={!!ask} onOpenChange={(o) => !o && setAsk(null)}>
        <AlertDialogContent data-testid="fill-confirm"><AlertDialogHeader><AlertDialogTitle>Cancel {ask?.number}?</AlertDialogTitle>
          <AlertDialogDescription>The packs are taken out of stock, and the bulk oil and bottles go back. If those packs are already sold, this is refused.</AlertDialogDescription></AlertDialogHeader>
          <AlertDialogFooter><AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction onClick={async () => { if (!ask) return; try { await cancel.mutateAsync({ cancel: ask.id }); toast.success("Filling cancelled"); } catch { /* shown */ } setAsk(null); }}>Cancel filling</AlertDialogAction></AlertDialogFooter></AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
