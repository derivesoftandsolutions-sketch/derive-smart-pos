"use client";
import { useState } from "react";
import { Lock, Plus } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api";
import { rupees } from "@/lib/utils";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { type Batch, showQty, useBatches, useCancelBatch, useOilSettings, useSaveOilSettings } from "../api";
import { BatchDialog } from "./BatchDialog";

/** The oil mill: its switches (the mill itself and loose oil sale, both off until the owner turns them on) and the list of pressing batches. */
export function BatchesView() {
  const settings = useOilSettings();
  const save = useSaveOilSettings();
  const cancel = useCancelBatch();
  const [q, setQ] = useState("");
  const [adding, setAdding] = useState(false);
  const [ask, setAsk] = useState<Batch | null>(null);
  const s = settings.data;
  const list = useBatches(q, "", !!s?.enabled);
  if (!s) return <Skeleton className="h-64 w-full max-w-2xl" />;
  if (!s.allowed) return <Card className="max-w-xl"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">The oil mill is not included in your plan.</p></CardContent></Card>;
  return (
    <div className="space-y-4" data-testid="oil-batches">
      <Card className="max-w-2xl"><CardHeader><CardTitle className="text-base">Oil mill</CardTitle><CardDescription>Pressing batches, packing and the oil mill's own reports.</CardDescription></CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center justify-between gap-3 rounded-md border p-3">
            <div><Label htmlFor="omon">Use the oil mill</Label><p className="text-xs text-muted-foreground">Off by default.</p></div>
            <Switch id="omon" checked={s.enabled} disabled={save.isPending} onCheckedChange={(on) => save.mutate({ enabled: on })} />
          </div>
          <div className="flex items-center justify-between gap-3 rounded-md border p-3">
            <div><Label htmlFor="omloose">Loose oil sale</Label><p className="text-xs text-muted-foreground">Sell oil by quantity or by rupee amount straight from the bulk stock. Off by default; when off, the till does not show it and the server refuses it.</p></div>
            <Switch id="omloose" data-testid="loose-switch" checked={s.loose_sale} disabled={!s.enabled || save.isPending} onCheckedChange={(on) => save.mutate({ loose_sale: on })} />
          </div>
        </CardContent></Card>
      {s.enabled && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <Input className="w-64" placeholder="Search number, oil or vendor" aria-label="Search batches" value={q} onChange={(e) => setQ(e.target.value)} />
            <Button className="ml-auto" onClick={() => setAdding(true)} data-testid="new-batch"><Plus className="mr-2 h-4 w-4" />New batch</Button>
          </div>
          <Card><CardContent className="p-0">
            {list.error instanceof ApiError ? <p className="p-6 text-sm text-destructive">{list.error.message}</p>
              : !list.data ? <Skeleton className="h-40 w-full" />
              : list.data.items.length === 0 ? <p className="p-6 text-sm text-muted-foreground">No batches yet.</p> : (
                <Table data-testid="batch-table"><TableHeader><TableRow><TableHead>Batch</TableHead><TableHead>Seed</TableHead><TableHead>Oil</TableHead><TableHead className="text-right">Yield</TableHead><TableHead className="text-right">Cost per unit</TableHead><TableHead /></TableRow></TableHeader>
                  <TableBody>{list.data.items.map((b) => (
                    <TableRow key={b.id} className={b.state === "cancelled" ? "opacity-60" : ""}>
                      <TableCell><span className="font-mono">{b.number}</span>{b.state === "cancelled" && <Badge variant="secondary" className="ml-2">Cancelled</Badge>}<div className="text-xs text-muted-foreground">{new Date(b.at).toLocaleDateString("en-IN")}{b.vendor_name && ` · ${b.vendor_name}`}</div></TableCell>
                      <TableCell>{b.seed.name}<div className="text-xs text-muted-foreground">{showQty(b.seed_milli)} for {rupees(b.seed_cost_paise)}</div></TableCell>
                      <TableCell>{b.oil.name}<div className="text-xs text-muted-foreground">{showQty(b.oil_milli)}{b.cake && ` · cake ${showQty(b.cake_milli)}`}</div></TableCell>
                      <TableCell className="text-right">{(b.yield_bp / 100).toFixed(1)}%</TableCell>
                      <TableCell className="text-right">{rupees(b.oil_unit_paise)}</TableCell>
                      <TableCell className="text-right">{b.state === "active" && <Button size="sm" variant="outline" disabled={cancel.isPending}
                        onClick={() => setAsk(b)}>Cancel</Button>}</TableCell></TableRow>))}</TableBody></Table>)}
          </CardContent></Card>
        </>
      )}
      <AlertDialog open={!!ask} onOpenChange={(o) => !o && setAsk(null)}>
        <AlertDialogContent data-testid="batch-confirm">
          <AlertDialogHeader><AlertDialogTitle>Cancel batch {ask?.number}?</AlertDialogTitle>
            <AlertDialogDescription>Seed goes back into stock and the oil and cake made are taken out. The batch stays in the list, marked cancelled. If the oil is already sold, this is refused.</AlertDialogDescription></AlertDialogHeader>
          <AlertDialogFooter><AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction onClick={async () => { if (!ask) return; try { await cancel.mutateAsync(ask.id); toast.success("Batch cancelled"); } catch { /* the hook showed the error */ } setAsk(null); }}>Cancel batch</AlertDialogAction></AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      <BatchDialog open={adding} onClose={() => setAdding(false)} />
    </div>
  );
}
