"use client";
import { useState } from "react";
import { Plus } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useOilSettings } from "../api";
import { type Rate, useRateAction, useRates } from "../jobApi";
import { type Picked, ProductPick } from "./ProductPick";

/** Oil expeller charge: what the mill charges per kg of a customer's seed. */
export function RatesView() {
  const s = useOilSettings();
  const rates = useRates();
  const act = useRateAction();
  const [dlg, setDlg] = useState<{ row: Rate | null } | null>(null);
  const [seed, setSeed] = useState<Picked | null>(null);
  const [svc, setSvc] = useState<Picked | null>(null);
  const [rate, setRate] = useState("");
  if (s.data && (!s.data.allowed || !s.data.enabled)) return <p className="text-sm text-muted-foreground">Switch the oil mill on from the Batches page first.</p>;
  const open = (row: Rate | null) => { setDlg({ row }); setSeed(null); setSvc(null); setRate(row ? String(row.rate_paise / 100) : ""); };
  async function save(e: React.FormEvent) {
    e.preventDefault();
    const p = toPaise(rate), row = dlg?.row;
    if (p === null || (!row && !seed)) return void toast.error("Choose the seed and enter the charge per kg, like 8 or 7.50.");
    try {
      await act.mutateAsync({ id: row?.id, body: { rate_paise: p, ...(row ? {} : { seed_product_id: seed!.id }), ...(svc ? { service_product_id: svc.id } : {}) } });
      toast.success("Saved"); setDlg(null);
    } catch { /* shown by the hook */ }
  }
  return (
    <div className="space-y-4" data-testid="rates">
      <div className="flex justify-end"><Button onClick={() => open(null)} data-testid="new-rate"><Plus className="mr-2 h-4 w-4" />New charge</Button></div>
      <Card><CardContent className="p-0">
        {!rates.data ? <Skeleton className="h-24 w-full" /> : rates.data.items.length === 0 ? <p className="p-6 text-sm text-muted-foreground">No charges yet. Add one per seed before receiving a customer's seed.</p> : (
          <Table data-testid="rate-table"><TableHeader><TableRow><TableHead>Seed</TableHead><TableHead className="text-right">Charge per kg</TableHead><TableHead>Billed as</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>{rates.data.items.map((r) => (
              <TableRow key={r.id} className={r.is_active ? "" : "opacity-60"}>
                <TableCell>{r.seed.name}{!r.is_active && <Badge variant="secondary" className="ml-2">Hidden</Badge>}</TableCell><TableCell className="text-right">{rupees(r.rate_paise)}</TableCell>
                <TableCell className="text-sm text-muted-foreground">{r.service?.name ?? "Not linked to a bill item"}</TableCell>
                <TableCell className="space-x-1 text-right"><Button size="sm" variant="outline" onClick={() => open(r)}>Edit</Button>
                  <Switch aria-label={`${r.seed.name} in use`} checked={r.is_active} onCheckedChange={(on) => act.mutate({ id: r.id, body: { is_active: on } })} /></TableCell></TableRow>))}</TableBody></Table>)}
      </CardContent></Card>
      <Dialog open={!!dlg} onOpenChange={(o) => !o && setDlg(null)}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg" data-testid="rate-dialog">
          <DialogHeader><DialogTitle>{dlg?.row ? `Charge for ${dlg.row.seed.name}` : "New expeller charge"}</DialogTitle>
            <DialogDescription>The charge is worked out on the kg of seed the customer brings. Link a service product (like "Oil expelling: Groundnut", with no stock) to bill it at the till.</DialogDescription></DialogHeader>
          <form onSubmit={save} className="space-y-4">
            {!dlg?.row && <ProductPick label="Seed" value={seed} onChange={setSeed} testId="rpick-seed" />}
            <div className="space-y-2"><Label htmlFor="r-rate">Charge per kg of seed (₹)</Label><Input id="r-rate" inputMode="decimal" value={rate} onChange={(e) => setRate(e.target.value)} /></div>
            <ProductPick label="Service product for the bill (optional)" value={svc} onChange={setSvc} testId="rpick-svc" />
            <LoadingButton type="submit" isLoading={act.isPending} className="w-full" data-testid="rate-save">Save</LoadingButton>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
