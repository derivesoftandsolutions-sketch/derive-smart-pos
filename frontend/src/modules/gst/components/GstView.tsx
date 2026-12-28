"use client";
import { useEffect, useState } from "react";
import { AlertTriangle, Download, Lock } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useGstStates } from "@/modules/store/api";
import { CaCard } from "./CaCard";
import { type GstReport, type GstTable, type RateRow, type Tax5, gstCsvUrl, useGstReport, useGstSettings, useSaveGstSettings } from "../api";

const iso = (d: Date) => d.toLocaleDateString("en-CA");
function monthRange(back: number): [string, string] {
  const now = new Date();
  const a = new Date(now.getFullYear(), now.getMonth() - back, 1), b = new Date(now.getFullYear(), now.getMonth() - back + 1, 0);
  return [iso(a), iso(back === 0 ? now : b)];
}
const PRESETS: { label: string; range: () => [string, string] }[] = [
  { label: "This month", range: () => monthRange(0) }, { label: "Last month", range: () => monthRange(1) },
  { label: "Last quarter", range: () => { const n = new Date(); const q = Math.floor(n.getMonth() / 3) - 1; const y = q < 0 ? n.getFullYear() - 1 : n.getFullYear(); const s = (q + 4) % 4 * 3; return [iso(new Date(y, s, 1)), iso(new Date(y, s + 3, 0))]; } },
];
const pct = (bp: number) => `${bp / 100}%`;
const qty = (m: number) => (m / 1000).toLocaleString("en-IN", { maximumFractionDigits: 3 });
const money = (p: number) => rupees(p);
const taxSum = (t: Tax5) => t.igst_paise + t.cgst_paise + t.sgst_paise + t.cess_paise;

function Empty({ text }: { text: string }) { return <p className="p-6 text-sm text-muted-foreground">{text}</p>; }
function Csv({ table, from, to }: { table: GstTable; from: string; to: string }) {
  return <Button variant="outline" size="sm" asChild><a href={gstCsvUrl(table, from, to)} download data-testid={`gst-csv-${table}`}><Download className="mr-2 h-4 w-4" />CSV</a></Button>;
}
const TaxHead = () => <><TableHead className="text-right">Taxable</TableHead><TableHead className="text-right">IGST</TableHead><TableHead className="text-right">CGST</TableHead><TableHead className="text-right">SGST</TableHead></>;
const TaxCells = ({ r }: { r: RateRow }) => <><TableCell className="text-right">{money(r.taxable_paise)}</TableCell><TableCell className="text-right">{money(r.igst_paise)}</TableCell><TableCell className="text-right">{money(r.cgst_paise)}</TableCell><TableCell className="text-right">{money(r.sgst_paise)}</TableCell></>;

/** Switch GST on, say how often the shop files and where the "large" line is for sales to other states. */
function GstSettingsCard() {
  const { data } = useGstSettings();
  const save = useSaveGstSettings();
  const [limit, setLimit] = useState("");
  useEffect(() => { if (data) setLimit(String(data.b2cl_limit_paise / 100)); }, [data]);
  if (!data) return <Skeleton className="h-40 w-full" />;
  if (!data.allowed) return <Card className="max-w-xl"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">GST reports are not included in your plan.</p></CardContent></Card>;
  async function saveLimit() {
    const p = toPaise(limit);
    if (p === null) return void toast.error("The limit: an amount in rupees like 100000.");
    try { await save.mutateAsync({ b2cl_limit_paise: p }); } catch { return; }
    toast.success("Saved");
  }
  return (
    <Card className="mb-4" data-testid="gst-settings">
      <CardHeader><CardTitle className="text-base">GST set-up</CardTitle><CardDescription>Turn this on to ask for the customer's GSTIN and state, and to show the buyer's GSTIN on invoices. The reports below always work from the bills already made.</CardDescription></CardHeader>
      <CardContent className="grid gap-4 sm:grid-cols-3">
        <div className="flex items-center justify-between gap-3 rounded-md border p-3 sm:col-span-3">
          <div><Label htmlFor="gston">Business customers and GSTIN</Label><p className="text-xs text-muted-foreground">Off by default. Bills to a customer with a GSTIN go into the B2B table.</p></div>
          <Switch id="gston" checked={data.enabled} disabled={save.isPending} onCheckedChange={(on) => save.mutate({ enabled: on })} />
        </div>
        <div className="space-y-2"><Label>How often you file</Label>
          <Select value={data.filing} onValueChange={(v) => save.mutate({ filing: v as "monthly" | "quarterly" })}>
            <SelectTrigger className="w-full" data-testid="gst-filing"><SelectValue /></SelectTrigger>
            <SelectContent><SelectItem value="monthly">Every month</SelectItem><SelectItem value="quarterly">Every quarter (QRMP)</SelectItem></SelectContent>
          </Select></div>
        <div className="space-y-2 sm:col-span-2"><Label htmlFor="gstlimit">Other-state sale to a consumer is listed bill by bill above (₹)</Label>
          <div className="flex gap-2"><Input id="gstlimit" inputMode="decimal" className="max-w-40" value={limit} onChange={(e) => setLimit(e.target.value)} /><LoadingButton type="button" isLoading={save.isPending} onClick={saveLimit} variant="outline">Save</LoadingButton></div>
          <p className="text-xs text-muted-foreground">₹1,00,000 since August 2024 (it was ₹2,50,000 before). Change it only if the rule changes again.</p></div>
      </CardContent>
    </Card>
  );
}

function Summary({ d, from, to }: { d: GstReport; from: string; to: string }) {
  const b = d.gstr3b;
  const tiles = [
    { id: "taxable", label: "Taxable sales (net)", value: money(d.net.taxable_paise) },
    { id: "cgst", label: "CGST", value: money(d.net.cgst_paise) },
    { id: "sgst", label: "SGST", value: money(d.net.sgst_paise) },
    { id: "igst", label: "IGST", value: money(d.net.igst_paise) },
  ];
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{tiles.map((t) => <Card key={t.id}><CardContent className="pt-4"><p className="text-sm text-muted-foreground">{t.label}</p><p className="text-2xl font-semibold" data-testid={`gst-${t.id}`}>{t.value}</p></CardContent></Card>)}</div>
      <Card><CardHeader><CardTitle className="text-base">Tax to pay on sales</CardTitle><CardDescription>Sales less credit notes. Input tax credit on purchases is taken off in the box below.</CardDescription><CardAction><Csv table="summary" from={from} to={to} /></CardAction></CardHeader>
        <CardContent className="p-0">
          <Table data-testid="gst-by-rate"><TableHeader><TableRow><TableHead>Rate</TableHead><TaxHead /><TableHead className="text-right">Tax</TableHead></TableRow></TableHeader>
            <TableBody>
              {d.by_rate.map((r) => <TableRow key={r.rate_bp}><TableCell>{pct(r.rate_bp)}</TableCell><TaxCells r={r} /><TableCell className="text-right">{money(taxSum(r))}</TableCell></TableRow>)}
              <TableRow className="font-semibold"><TableCell>Total</TableCell><TaxCells r={{ rate_bp: 0, ...d.net }} /><TableCell className="text-right" data-testid="gst-payable">{money(b.tax_payable_paise)}</TableCell></TableRow>
            </TableBody></Table>
        </CardContent></Card>
      <Card data-testid="gst-itc-box"><CardHeader><CardTitle className="text-base">Input tax credit and net to pay</CardTitle><CardDescription>GST you paid on purchases from suppliers with a GSTIN. The portal still decides what you can claim: check it against your GSTR-2B.</CardDescription></CardHeader>
        <CardContent className="space-y-1 text-sm">
          <p>Tax on sales <b>{money(b.tax_payable_paise)}</b> − input credit <b data-testid="gst-itc-total">{money(b.itc_paise)}</b> = <b data-testid="gst-net-payable">{money(b.net_payable_paise)}</b>{b.net_payable_paise < 0 && <span className="text-muted-foreground"> (more credit than tax: carried forward)</span>}</p>
          {d.itc.blocked_tax_paise > 0 && <p className="text-amber-700 dark:text-amber-400" data-testid="gst-itc-blocked">{money(d.itc.blocked_tax_paise)} of GST on purchase {d.itc.blocked.join(", ")} is not counted: the supplier has no GSTIN.</p>}
        </CardContent></Card>
      <Card><CardHeader><CardTitle className="text-base">For your GSTR-3B</CardTitle><CardDescription>Table 3.1 and 3.2, worked out from the same bills.</CardDescription></CardHeader>
        <CardContent className="space-y-1 text-sm">
          <p>3.1(a) Taxable outward supplies: <b>{money(b.outward_taxable.taxable_paise)}</b> · IGST {money(b.outward_taxable.igst_paise)} · CGST {money(b.outward_taxable.cgst_paise)} · SGST {money(b.outward_taxable.sgst_paise)}</p>
          <p>3.1(c) Nil rated or exempt: <b>{money(b.nil_exempt.taxable_paise)}</b></p>
          {b.inter_state_unregistered.length > 0 && <div><p className="mt-2 font-medium">3.2 Sales to other states (consumers)</p>
            <ul className="text-muted-foreground">{b.inter_state_unregistered.map((r) => <li key={r.pos}>State {r.pos}: {money(r.taxable_paise)} taxable, IGST {money(r.igst_paise)}</li>)}</ul></div>}
          <p className="pt-2 text-xs text-muted-foreground">{d.counts.invoices} bills and {d.counts.notes} credit notes in this period. Cancelled bills are left out.</p>
        </CardContent></Card>
    </div>
  );
}

function Rows({ title, hint, table, from, to, count, children }: { title: string; hint: string; table: GstTable; from: string; to: string; count: number; children: React.ReactNode }) {
  return (
    <Card><CardHeader><CardTitle className="text-base">{title}</CardTitle><CardDescription>{hint}</CardDescription>{count > 0 && <CardAction><Csv table={table} from={from} to={to} /></CardAction>}</CardHeader>
      <CardContent className="p-0">{count === 0 ? <Empty text="Nothing in this period." /> : <div className="overflow-x-auto">{children}</div>}</CardContent></Card>
  );
}

/** GSTR-1 style tables and a GSTR-3B summary for any period, with CSV files for each table. Working reports for the shop or its accountant; they are not filed from here. */
export function GstView() {
  const [from, setFrom] = useState(monthRange(1)[0]);
  const [to, setTo] = useState(monthRange(1)[1]);
  const q = useGstReport(from, to);
  const d = q.data;
  const states = useGstStates();
  const stateName = (c: string) => `${c}-${states.data?.find((s) => s.code === c)?.name ?? ""}`;
  const err = q.error instanceof ApiError ? q.error : null;

  return (
    <>
      <GstSettingsCard />
      <CaCard />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Input type="date" aria-label="From" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} className="w-40" data-testid="gst-from" />
        <Input type="date" aria-label="To" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} className="w-40" data-testid="gst-to" />
        {PRESETS.map((p) => <Button key={p.label} variant="outline" size="sm" onClick={() => { const [a, b] = p.range(); setFrom(a); setTo(b); }}>{p.label}</Button>)}
      </div>
      {err && err.code !== "FEATURE_LOCKED" && <Alert variant="destructive" className="mb-4"><AlertDescription>{err.message}</AlertDescription></Alert>}
      {d?.checks.map((c) => <Alert key={c.code} className="mb-3" data-testid={`gst-check-${c.code}`}><AlertTriangle className="h-4 w-4" /><AlertDescription>{c.message}</AlertDescription></Alert>)}
      {!d && !err && <Skeleton className="h-64 w-full" />}
      {d && (
        <Tabs defaultValue="summary" data-testid="gst-report">
          <TabsList className="mb-4 h-auto flex-wrap">
            <TabsTrigger value="summary">Summary</TabsTrigger>
            <TabsTrigger value="b2b">B2B ({d.counts.b2b})</TabsTrigger>
            <TabsTrigger value="b2cl">B2C large ({d.counts.b2cl})</TabsTrigger>
            <TabsTrigger value="b2cs">B2C small</TabsTrigger>
            <TabsTrigger value="cdn">Credit notes ({d.counts.notes})</TabsTrigger>
            <TabsTrigger value="hsn">HSN</TabsTrigger>
            <TabsTrigger value="itc">Purchases ({d.itc.rows.length})</TabsTrigger>
          </TabsList>
          <TabsContent value="summary"><Summary d={d} from={from} to={to} /></TabsContent>
          <TabsContent value="b2b"><Rows title="B2B: bills to businesses with a GSTIN" hint="One row for each bill and tax rate (GSTR-1 table 4A)." table="b2b" from={from} to={to} count={d.b2b.length}>
            <Table data-testid="gst-b2b"><TableHeader><TableRow><TableHead>GSTIN</TableHead><TableHead>Bill</TableHead><TableHead>Date</TableHead><TableHead>Place</TableHead><TableHead className="text-right">Rate</TableHead><TaxHead /></TableRow></TableHeader>
              <TableBody>{d.b2b.map((r, i) => <TableRow key={i}><TableCell className="font-mono text-xs">{r.gstin}<div className="font-sans text-muted-foreground">{r.name}</div></TableCell><TableCell>{r.number}</TableCell><TableCell>{r.date}</TableCell><TableCell>{stateName(r.pos)}</TableCell><TableCell className="text-right">{pct(r.rate_bp)}</TableCell><TaxCells r={r} /></TableRow>)}</TableBody></Table>
          </Rows></TabsContent>
          <TabsContent value="b2cl"><Rows title="B2C large: other-state sales to consumers over the limit" hint="Listed bill by bill (GSTR-1 table 5)." table="b2cl" from={from} to={to} count={d.b2cl.length}>
            <Table data-testid="gst-b2cl"><TableHeader><TableRow><TableHead>Bill</TableHead><TableHead>Date</TableHead><TableHead>Place</TableHead><TableHead className="text-right">Rate</TableHead><TaxHead /></TableRow></TableHeader>
              <TableBody>{d.b2cl.map((r, i) => <TableRow key={i}><TableCell>{r.number}</TableCell><TableCell>{r.date}</TableCell><TableCell>{stateName(r.pos)}</TableCell><TableCell className="text-right">{pct(r.rate_bp)}</TableCell><TaxCells r={r} /></TableRow>)}</TableBody></Table>
          </Rows></TabsContent>
          <TabsContent value="b2cs"><Rows title="B2C small: everything else sold to consumers" hint="Added up by state and tax rate, less small credit notes (GSTR-1 table 7)." table="b2cs" from={from} to={to} count={d.b2cs.length}>
            <Table data-testid="gst-b2cs"><TableHeader><TableRow><TableHead>Place</TableHead><TableHead className="text-right">Rate</TableHead><TaxHead /></TableRow></TableHeader>
              <TableBody>{d.b2cs.map((r, i) => <TableRow key={i}><TableCell>{stateName(r.pos)}</TableCell><TableCell className="text-right">{pct(r.rate_bp)}</TableCell><TaxCells r={r} /></TableRow>)}</TableBody></Table>
          </Rows></TabsContent>
          <TabsContent value="cdn" className="space-y-4">
            <Rows title="Credit notes to businesses" hint="Goods taken back from a customer with a GSTIN (GSTR-1 table 9B, registered)." table="cdnr" from={from} to={to} count={d.cdnr.length}>
              <Table data-testid="gst-cdnr"><TableHeader><TableRow><TableHead>GSTIN</TableHead><TableHead>Note</TableHead><TableHead>Bill</TableHead><TableHead className="text-right">Rate</TableHead><TaxHead /></TableRow></TableHeader>
                <TableBody>{d.cdnr.map((r, i) => <TableRow key={i}><TableCell className="font-mono text-xs">{r.gstin}</TableCell><TableCell>{r.number}<div className="text-muted-foreground">{r.date}</div></TableCell><TableCell>{r.invoice_number}</TableCell><TableCell className="text-right">{pct(r.rate_bp)}</TableCell><TaxCells r={r} /></TableRow>)}</TableBody></Table>
            </Rows>
            <Rows title="Credit notes for large other-state sales" hint="Against a bill listed in B2C large (table 9B, unregistered). Smaller credit notes are already taken off B2C small." table="cdnur" from={from} to={to} count={d.cdnur.length}>
              <Table data-testid="gst-cdnur"><TableHeader><TableRow><TableHead>Note</TableHead><TableHead>Bill</TableHead><TableHead className="text-right">Rate</TableHead><TaxHead /></TableRow></TableHeader>
                <TableBody>{d.cdnur.map((r, i) => <TableRow key={i}><TableCell>{r.number}<div className="text-muted-foreground">{r.date}</div></TableCell><TableCell>{r.invoice_number}</TableCell><TableCell className="text-right">{pct(r.rate_bp)}</TableCell><TaxCells r={r} /></TableRow>)}</TableBody></Table>
            </Rows>
          </TabsContent>
          <TabsContent value="hsn"><Rows title="HSN summary" hint="Quantity and value for each HSN code, unit and rate, less goods returned (GSTR-1 table 12)." table="hsn" from={from} to={to} count={d.hsn.length}>
            <Table data-testid="gst-hsn"><TableHeader><TableRow><TableHead>HSN</TableHead><TableHead>Item</TableHead><TableHead>Unit</TableHead><TableHead className="text-right">Qty</TableHead><TableHead className="text-right">Rate</TableHead><TaxHead /></TableRow></TableHeader>
              <TableBody>{d.hsn.map((r, i) => <TableRow key={i}><TableCell className="font-mono">{r.hsn || "-"}</TableCell><TableCell>{r.name}</TableCell><TableCell>{r.uqc}</TableCell><TableCell className="text-right">{qty(r.qty_milli)}</TableCell><TableCell className="text-right">{pct(r.rate_bp)}</TableCell><TaxCells r={r} /></TableRow>)}</TableBody></Table>
          </Rows></TabsContent>
          <TabsContent value="itc"><Rows title="Input tax credit: GST paid on purchases" hint="One row for each supplier bill and tax rate. Only bills from suppliers with a GSTIN, with GST noted on the purchase." table="itc" from={from} to={to} count={d.itc.rows.length}>
            <Table data-testid="gst-itc"><TableHeader><TableRow><TableHead>Supplier GSTIN</TableHead><TableHead>Purchase</TableHead><TableHead>Date</TableHead><TableHead>Place</TableHead><TableHead className="text-right">Rate</TableHead><TaxHead /></TableRow></TableHeader>
              <TableBody>{d.itc.rows.map((r, i) => <TableRow key={i}><TableCell className="font-mono text-xs">{r.gstin}<div className="font-sans text-muted-foreground">{r.name}</div></TableCell><TableCell>{r.number}{r.bill_no && <div className="text-muted-foreground">bill {r.bill_no}</div>}</TableCell><TableCell>{r.date}</TableCell><TableCell>{stateName(r.pos)}</TableCell><TableCell className="text-right">{pct(r.rate_bp)}</TableCell><TaxCells r={r} /></TableRow>)}</TableBody></Table>
          </Rows></TabsContent>
        </Tabs>
      )}
      <p className="mt-6 max-w-3xl text-xs text-muted-foreground">These are working reports from your bills. They are not sent to the GST portal. Give the CSV files to your accountant or paste them into the portal's offline tool, and have the totals checked before you file.</p>
    </>
  );
}
