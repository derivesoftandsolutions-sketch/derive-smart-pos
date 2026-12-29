"use client";
import Link from "next/link";
import { useState } from "react";
import { Plus, Receipt } from "lucide-react";
import { toast } from "sonner";
import { rupees } from "@/lib/utils";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { showQty, toMilli, useOilSettings } from "../api";
import { type Job, useJobAction, useJobs, useRates } from "../jobApi";
import { type Picked, ProductPick } from "./ProductPick";

type Dlg = { kind: "new" } | { kind: "press" | "deliver" | "cancel"; job: Job } | null;
const LABEL: Record<Job["state"], string> = { received: "Seed received", pressed: "Ready to collect", delivered: "Handed over", cancelled: "Cancelled" };

export function JobsView() {
  const s = useOilSettings();
  const [state, setState] = useState("open");
  const [q, setQ] = useState("");
  const [dlg, setDlg] = useState<Dlg>(null);
  const jobs = useJobs(state, q);
  if (s.data && (!s.data.allowed || !s.data.enabled)) return <p className="text-sm text-muted-foreground">Switch the oil mill on from the Batches page first.</p>;
  return (
    <div className="space-y-4" data-testid="jobs">
      <div className="flex flex-wrap items-center gap-2">
        {([["open", "Open"], ["delivered", "Handed over"], ["", "All"]] as const).map(([v, l]) => <Button key={v} size="sm" variant={state === v ? "default" : "outline"} onClick={() => setState(v)}>{l}</Button>)}
        <Input className="w-56" aria-label="Search jobs" placeholder="Name, phone or number" value={q} onChange={(e) => setQ(e.target.value)} />
        <Button className="ml-auto" onClick={() => setDlg({ kind: "new" })} data-testid="new-job"><Plus className="mr-2 h-4 w-4" />Receive seed</Button>
      </div>
      <Card><CardContent className="p-0">
        {!jobs.data ? <Skeleton className="h-32 w-full" /> : jobs.data.items.length === 0 ? <p className="p-6 text-sm text-muted-foreground">No jobs here.</p> : (
          <Table data-testid="job-table"><TableHeader><TableRow><TableHead>Job</TableHead><TableHead>Seed</TableHead><TableHead>Oil / cake</TableHead><TableHead className="text-right">Charge</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>{jobs.data.items.map((j) => (
              <TableRow key={j.id} className={j.state === "cancelled" ? "opacity-60" : ""}>
                <TableCell><span className="font-mono">{j.number}</span><Badge variant={j.state === "pressed" ? "default" : "secondary"} className="ml-2">{LABEL[j.state]}</Badge>
                  <div className="text-xs text-muted-foreground">{j.customer_name}{j.customer_phone && ` · ${j.customer_phone}`} · {new Date(j.at).toLocaleDateString("en-IN")}</div></TableCell>
                <TableCell>{j.seed.name}<div className="text-xs text-muted-foreground">{showQty(j.seed_milli)} kg</div></TableCell>
                <TableCell>{j.oil_milli === null ? "–" : `${showQty(j.oil_milli)} oil · ${showQty(j.cake_milli ?? 0)} cake`}{j.yield_bp !== null && <div className="text-xs text-muted-foreground">yield {(j.yield_bp / 100).toFixed(1)}%</div>}</TableCell>
                <TableCell className="text-right">{rupees(j.charge_paise)}<div className="text-xs text-muted-foreground">{rupees(j.rate_paise)} a kg{j.bill_ref && ` · ${j.bill_ref}`}</div></TableCell>
                <TableCell className="space-x-1 text-right">
                  {j.state === "received" && <Button size="sm" onClick={() => setDlg({ kind: "press", job: j })}>Pressed</Button>}
                  {j.state === "pressed" && <Button size="sm" onClick={() => setDlg({ kind: "deliver", job: j })}>Hand over</Button>}
                  {(j.state === "received" || j.state === "pressed") && <Button size="sm" variant="ghost" onClick={() => setDlg({ kind: "cancel", job: j })}>Cancel</Button>}</TableCell></TableRow>))}</TableBody></Table>)}
      </CardContent></Card>
      <NewJob open={dlg?.kind === "new"} onClose={() => setDlg(null)} />
      <StepDialog dlg={dlg && dlg.kind !== "new" ? dlg : null} onClose={() => setDlg(null)} />
    </div>
  );
}

function NewJob({ open, onClose }: { open: boolean; onClose: () => void }) {
  const act = useJobAction();
  const rates = useRates();
  const [seed, setSeed] = useState<Picked | null>(null);
  const [f, setF] = useState({ name: "", phone: "", qty: "", note: "" });
  const rate = rates.data?.items.find((r) => r.is_active && r.seed.id === seed?.id);
  const milli = toMilli(f.qty);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!seed || !f.name.trim() || !milli) return void toast.error("Enter the customer, the seed and the kg received.");
    try { await act.mutateAsync({ body: { customer_name: f.name, customer_phone: f.phone, seed_product_id: seed.id, seed_milli: milli, note: f.note } }); toast.success("Seed received"); setSeed(null); setF({ name: "", phone: "", qty: "", note: "" }); onClose(); } catch { /* shown */ }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg" data-testid="job-dialog">
        <DialogHeader><DialogTitle>Receive a customer's seed</DialogTitle><DialogDescription>The seed is the customer's, so it does not go into your stock.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-2"><Label htmlFor="j-name">Customer</Label><Input id="j-name" maxLength={120} value={f.name} onChange={set("name")} /></div>
            <div className="space-y-2"><Label htmlFor="j-phone">Phone</Label><Input id="j-phone" inputMode="tel" maxLength={20} value={f.phone} onChange={set("phone")} /></div>
          </div>
          <ProductPick label="Seed" value={seed} onChange={setSeed} testId="jpick-seed" />
          <div className="space-y-2"><Label htmlFor="j-qty">Seed received (kg)</Label><Input id="j-qty" inputMode="decimal" value={f.qty} onChange={set("qty")} /></div>
          {seed && !rate && rates.data && <p className="text-sm text-destructive" data-testid="no-rate">No charge is set for {seed.name}. Add it under Oil Expeller Charges first.</p>}
          {rate && milli && <p className="rounded-md bg-muted p-3 text-sm" data-testid="job-charge">Charge: <b>{rupees(Math.floor((milli * rate.rate_paise) / 1000))}</b> ({rupees(rate.rate_paise)} a kg).</p>}
          <div className="space-y-2"><Label htmlFor="j-note">Note (optional)</Label><Input id="j-note" maxLength={200} value={f.note} onChange={set("note")} /></div>
          <LoadingButton type="submit" isLoading={act.isPending} disabled={!!seed && !rate} className="w-full" data-testid="job-save">Receive seed</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function StepDialog({ dlg, onClose }: { dlg: Exclude<Dlg, { kind: "new" } | null> | null; onClose: () => void }) {
  const act = useJobAction();
  const [oil, setOil] = useState(""), [cake, setCake] = useState(""), [ref, setRef] = useState("");
  const job = dlg?.job;
  async function go(step: "press" | "deliver" | "cancel", body: Record<string, unknown>, ok: string) {
    try { await act.mutateAsync({ id: job!.id, step, body }); toast.success(ok); setOil(""); setCake(""); setRef(""); onClose(); } catch { /* shown */ }
  }
  if (dlg?.kind === "cancel") return (
    <AlertDialog open onOpenChange={(o) => !o && onClose()}>
      <AlertDialogContent data-testid="job-confirm"><AlertDialogHeader><AlertDialogTitle>Cancel {job!.number}?</AlertDialogTitle><AlertDialogDescription>The job stays in the list, marked cancelled. No stock changes.</AlertDialogDescription></AlertDialogHeader>
        <AlertDialogFooter><AlertDialogCancel>Keep it</AlertDialogCancel><AlertDialogAction onClick={() => go("cancel", {}, "Job cancelled")}>Cancel job</AlertDialogAction></AlertDialogFooter></AlertDialogContent>
    </AlertDialog>);
  return (
    <Dialog open={!!dlg} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md" data-testid="step-dialog">
        {dlg?.kind === "press" && job && <>
          <DialogHeader><DialogTitle>{job.number} pressed</DialogTitle><DialogDescription>What came out of {showQty(job.seed_milli)} kg of {job.seed.name} for {job.customer_name}.</DialogDescription></DialogHeader>
          <form onSubmit={(e) => { e.preventDefault(); const o = toMilli(oil), c = cake.trim() ? toMilli(cake) : 0; if (!o || c === null) return void toast.error("Enter the oil and the cake in kg or litres."); go("press", { oil_milli: o, cake_milli: c }, "Saved"); }} className="space-y-4">
            <div className="space-y-2"><Label htmlFor="p-oil">Oil (litres or kg)</Label><Input id="p-oil" inputMode="decimal" value={oil} onChange={(e) => setOil(e.target.value)} /></div>
            <div className="space-y-2"><Label htmlFor="p-cake">Cake (kg)</Label><Input id="p-cake" inputMode="decimal" value={cake} onChange={(e) => setCake(e.target.value)} /></div>
            <LoadingButton type="submit" isLoading={act.isPending} className="w-full" data-testid="press-save">Save</LoadingButton></form></>}
        {dlg?.kind === "deliver" && job && <>
          <DialogHeader><DialogTitle>Hand over {job.number}</DialogTitle><DialogDescription>{job.customer_name} collects {showQty(job.oil_milli ?? 0)} oil and {showQty(job.cake_milli ?? 0)} cake. Charge {rupees(job.charge_paise)}.</DialogDescription></DialogHeader>
          {job.service_product_id && <Button asChild variant="outline" className="w-full" data-testid="bill-it"><Link href={`/admin/pos?add=${job.service_product_id}&qty=${job.seed_milli}`}><Receipt className="mr-2 h-4 w-4" />Bill the charge at the till</Link></Button>}
          <form onSubmit={(e) => { e.preventDefault(); go("deliver", { bill_ref: ref }, "Handed over"); }} className="space-y-4">
            <div className="space-y-2"><Label htmlFor="d-ref">Bill number (optional)</Label><Input id="d-ref" maxLength={40} value={ref} onChange={(e) => setRef(e.target.value)} /></div>
            <LoadingButton type="submit" isLoading={act.isPending} className="w-full" data-testid="deliver-save">Handed over</LoadingButton></form></>}
      </DialogContent>
    </Dialog>
  );
}
