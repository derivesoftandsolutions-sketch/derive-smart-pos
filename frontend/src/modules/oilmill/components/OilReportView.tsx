"use client";
import { useState } from "react";
import { rupees } from "@/lib/utils";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { showQty, useOilSettings } from "../api";
import { useOilReport } from "../boardApi";

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const Tile = ({ label, value, id }: { label: string; value: string; id: string }) => <Card><CardContent className="pt-6"><p className="text-sm text-muted-foreground">{label}</p><p className="text-2xl font-semibold" data-testid={id}>{value}</p></CardContent></Card>;

export function OilReportView() {
  const s = useOilSettings();
  const now = new Date();
  const [from, setFrom] = useState(iso(new Date(now.getFullYear(), now.getMonth(), 1)));
  const [to, setTo] = useState(iso(now));
  const r = useOilReport(from, to);
  if (s.data && (!s.data.allowed || !s.data.enabled)) return <p className="text-sm text-muted-foreground">Switch the oil mill on from the Batches page first.</p>;
  return (
    <div className="space-y-4" data-testid="oil-report">
      <div className="flex flex-wrap items-center gap-2"><Input type="date" className="w-40" aria-label="From" value={from} onChange={(e) => setFrom(e.target.value)} /><span className="text-sm">to</span><Input type="date" className="w-40" aria-label="To" value={to} onChange={(e) => setTo(e.target.value)} /></div>
      {!r.data ? <Skeleton className="h-40 w-full" /> : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Tile id="rep-batches" label="Pressing batches" value={String(r.data.pressing.batches)} />
            <Tile id="rep-yield" label="Average yield" value={`${(r.data.pressing.yield_bp / 100).toFixed(1)}%`} />
            <Tile id="rep-jobs" label="Job work charges" value={rupees(r.data.job_work.charge_paise)} />
            <Tile id="rep-collected" label="Job work collected" value={rupees(r.data.job_work.collected_paise)} />
          </div>
          <Card><CardHeader><CardTitle className="text-base">Pressing: seed {showQty(r.data.pressing.seed_milli)}, oil {showQty(r.data.pressing.oil_milli)}, cake {showQty(r.data.pressing.cake_milli)}</CardTitle></CardHeader><CardContent className="p-0">
            {r.data.pressing.items.length === 0 ? <p className="p-6 pt-0 text-sm text-muted-foreground">No batches in this period.</p> : (
              <Table><TableHeader><TableRow><TableHead>Batch</TableHead><TableHead>Oil</TableHead><TableHead className="text-right">Seed</TableHead><TableHead className="text-right">Oil</TableHead><TableHead className="text-right">Yield</TableHead><TableHead className="text-right">Cost per unit</TableHead></TableRow></TableHeader>
                <TableBody>{r.data.pressing.items.map((b) => <TableRow key={b.number}><TableCell className="font-mono">{b.number}</TableCell><TableCell>{b.oil}</TableCell><TableCell className="text-right">{showQty(b.seed_milli)}</TableCell><TableCell className="text-right">{showQty(b.oil_milli)}</TableCell><TableCell className="text-right">{(b.yield_bp / 100).toFixed(1)}%</TableCell><TableCell className="text-right">{rupees(b.oil_unit_paise)}</TableCell></TableRow>)}</TableBody></Table>)}
          </CardContent></Card>
          <Card><CardHeader><CardTitle className="text-base">Packs: cost against selling price (now)</CardTitle></CardHeader><CardContent className="p-0">
            {r.data.packs.length === 0 ? <p className="p-6 pt-0 text-sm text-muted-foreground">No pack sizes yet.</p> : (
              <Table data-testid="rep-packs"><TableHeader><TableRow><TableHead>Pack</TableHead><TableHead className="text-right">Cost</TableHead><TableHead className="text-right">Sells at</TableHead><TableHead className="text-right">Margin</TableHead><TableHead className="text-right">Filled in period</TableHead></TableRow></TableHeader>
                <TableBody>{r.data.packs.map((p) => <TableRow key={p.label + p.oil}><TableCell>{p.oil} · {p.label}</TableCell><TableCell className="text-right">{rupees(p.cost_paise)}</TableCell><TableCell className="text-right">{rupees(p.price_paise)}</TableCell>
                  <TableCell className={`text-right ${p.margin_paise < 0 ? "text-red-600" : ""}`}>{rupees(p.margin_paise)} ({(p.margin_bp / 100).toFixed(1)}%)</TableCell><TableCell className="text-right">{p.packs_filled}</TableCell></TableRow>)}</TableBody></Table>)}
          </CardContent></Card>
        </>)}
    </div>
  );
}
