"use client";
import { useEffect, useState } from "react";
import { Plus, Trash2, X } from "lucide-react";
import { toast } from "sonner";
import { useDebounced } from "@/hooks/useDebounced";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import type { Product } from "@/types";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { usePurchaseDraft } from "@/store/purchase-draft.store";
import { useProducts } from "@/modules/catalog/api";
import { useCreatePurchase, useSuppliers } from "../api";
import { SupplierFormDialog } from "./SupplierFormDialog";

interface Row { product: Pick<Product, "id" | "name" | "unit">; qty: string; cost: string; gst: string; hsn: string }   // gst: the rate in percent as typed ("" = none)
const NONE = "none";
const today = () => new Date().toLocaleDateString("en-CA");
const lineBase = (r: Row) => Math.round((Math.round(Number(r.qty) * 1000) * (toPaise(r.cost) ?? 0)) / 1000) || 0;
const rateBp = (t: string) => { const n = Number(t); return t.trim() === "" || !Number.isFinite(n) ? 0 : Math.round(n * 100); };
/** (GST on the line, what the line costs): the same sum the server makes. Inclusive: the typed cost already holds the GST; otherwise it is added on top. */
const lineTax = (r: Row, inclusive: boolean): [number, number] => {
  const base = lineBase(r), bp = rateBp(r.gst);
  if (bp <= 0) return [0, base];
  if (inclusive) return [base - Math.floor((2 * base * 10000 + (10000 + bp)) / (2 * (10000 + bp))), base];
  const tax = Math.floor((2 * base * bp + 10000) / 20000);
  return [tax, base + tax];
};

/** Stock bought from a supplier (kind purchase) or made in the shop (kind production): adds the stock and can update each product's cost price. A purchase also records what is still owed. */
export function PurchaseForm({ onDone, kind = "purchase" }: { onDone: (number: string) => void; kind?: "purchase" | "production" }) {
  const making = kind === "production";
  const create = useCreatePurchase(kind);
  const suppliers = useSuppliers("", false, 0, 200);
  const [rows, setRows] = useState<Row[]>([]);
  const [q, setQ] = useState("");
  const [supplier, setSupplier] = useState(NONE);
  const [billNo, setBillNo] = useState("");
  const [date, setDate] = useState(today());
  const [paid, setPaid] = useState("");
  const [method, setMethod] = useState("cash");
  const [note, setNote] = useState("");
  const [updateCost, setUpdateCost] = useState(true);
  const [inclusive, setInclusive] = useState(true);   // the typed cost already holds the GST
  const [adding, setAdding] = useState(false);
  const takeDraft = usePurchaseDraft((s) => s.take);
  useEffect(() => {      // a purchase started from the reorder list: its items, suggested quantities and supplier are filled in
    if (making) return;
    const d = takeDraft();
    if (!d) return;
    setRows(d.lines.map((l) => ({ product: { id: l.product_id, name: l.name, unit: l.unit }, qty: l.qty, cost: l.cost, gst: "", hsn: "" })));
    if (d.supplierId) setSupplier(d.supplierId);
    setNote("From the reorder list");
  }, [making, takeDraft]);
  const term = useDebounced(q.trim(), 200);
  const found = useProducts({ q: term, category: "", brand: "", low: false, hidden: false, offset: 0 });

  const lineTotal = (r: Row) => lineTax(r, inclusive)[1];
  const total = rows.reduce((t, r) => t + lineTotal(r), 0);
  const gstTotal = making ? 0 : rows.reduce((t, r) => t + lineTax(r, inclusive)[0], 0);
  const chosen = suppliers.data?.suppliers.find((s) => s.id === supplier);
  const blocked = gstTotal > 0 && !(chosen && chosen.gstin);                                // GST can only be claimed back on a bill from a supplier with a GSTIN
  const paidPaise = paid.trim() === "" ? 0 : (toPaise(paid) ?? NaN);
  const due = total - (Number.isNaN(paidPaise) ? 0 : paidPaise);
  const setRow = (i: number, k: "qty" | "cost" | "gst" | "hsn", v: string) => setRows((rs) => rs.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  const pick = (p: Product) => {
    setRows((rs) => rs.some((r) => r.product.id === p.id) ? rs : [...rs, { product: p, qty: "1", cost: p.cost_paise ? String(p.cost_paise / 100) : "", gst: p.gst_rate_bp ? String(p.gst_rate_bp / 100) : "", hsn: p.hsn ?? "" }]);
    setQ("");
  };

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (rows.length === 0) return void toast.error("Add at least one product.");
    if (!making && Number.isNaN(paidPaise)) return void toast.error("Amount paid: type an amount like 500.");
    if (rows.some((r) => r.gst.trim() !== "" && (!Number.isFinite(Number(r.gst)) || Number(r.gst) < 0 || Number(r.gst) > 40))) return void toast.error("GST %: a number from 0 to 40.");
    try {
      const r = await create.mutateAsync({ supplier_id: making || supplier === NONE ? undefined : supplier, bill_no: billNo, date, note, paid: making ? "" : paid.trim(), method, update_cost: updateCost, cost_includes_gst: inclusive,
        lines: rows.map((x) => ({ product_id: x.product.id, qty: x.qty, cost: x.cost, ...(making ? {} : { tax_bp: rateBp(x.gst), hsn: x.hsn }) })) });
      toast.success(`${making ? "Production" : "Purchase"} ${r.purchase.number} saved. Stock added.`);
      setRows([]); setPaid(""); setBillNo(""); setNote(""); setSupplier(NONE);
      onDone(r.purchase.number);
    } catch { /* the error toast was shown by the hook */ }
  }

  return (
    <form onSubmit={save} className="space-y-4" data-testid="purchase-form">
      <Card>
        <CardHeader><CardTitle className="text-base">{making ? "Production details" : "Supplier and bill"}</CardTitle></CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {!making && (<>
          <div className="space-y-1.5 lg:col-span-2"><Label htmlFor="psup">Supplier</Label>
            <div className="flex gap-2">
              <Select value={supplier} onValueChange={setSupplier}><SelectTrigger id="psup" className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value={NONE}>No supplier (bought for cash)</SelectItem>{suppliers.data?.suppliers.map((s) => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent></Select>
              <Button type="button" variant="outline" onClick={() => setAdding(true)} data-testid="purchase-new-supplier"><Plus className="h-4 w-4" /></Button>
            </div></div>
          <div className="space-y-1.5"><Label htmlFor="pbill">Supplier's bill no.</Label><Input id="pbill" value={billNo} maxLength={40} onChange={(e) => setBillNo(e.target.value)} /></div>
          </>)}
          <div className="space-y-1.5"><Label htmlFor="pdate">{making ? "Made on" : "Date"}</Label><Input id="pdate" type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} /></div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="text-base">{making ? "Products made" : "Products bought"}</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="relative"><Input placeholder="Search a product by name, code or barcode" aria-label="Search product" value={q} onChange={(e) => setQ(e.target.value)} />
            {!!q.trim() && !!term && found.data && (
              <ul className="absolute z-10 mt-1 max-h-56 w-full divide-y overflow-y-auto rounded-md border bg-popover text-sm shadow" data-testid="purchase-matches">
                {found.data.products.length === 0 && <li className="px-3 py-2 text-muted-foreground">No product found.</li>}
                {found.data.products.slice(0, 8).map((p) => <li key={p.id}><button type="button" className="flex w-full justify-between px-3 py-1.5 text-left hover:bg-muted" onClick={() => pick(p)}><span>{p.name}</span><span className="text-xs text-muted-foreground">{p.stock} {p.unit} in stock</span></button></li>)}
              </ul>)}</div>
          {rows.length === 0 ? <p className="text-sm text-muted-foreground">Search above and pick the products {making ? "you made" : "you bought"}.</p> : (
            <div className="space-y-2" data-testid="purchase-lines">
              {rows.map((r, i) => (
                <div key={r.product.id} className={`grid ${making ? "grid-cols-[1fr_6rem_7rem_6rem_auto]" : "grid-cols-[1fr_6rem_7rem_5rem_6rem_6rem_auto]"} items-center gap-2`} data-testid="purchase-line">
                  <span className="truncate text-sm font-medium">{r.product.name}<span className="ml-1 text-xs text-muted-foreground">({r.product.unit})</span></span>
                  <Input aria-label={`Quantity of ${r.product.name}`} inputMode="decimal" value={r.qty} onChange={(e) => setRow(i, "qty", e.target.value)} />
                  <Input aria-label={`${making ? "Production cost" : "Cost"} per ${r.product.unit} of ${r.product.name}`} inputMode="decimal" placeholder={making ? "Production cost each" : "Purchase price each"} value={r.cost} onChange={(e) => setRow(i, "cost", e.target.value)} />
                  {!making && <Input aria-label={`GST percent of ${r.product.name}`} inputMode="decimal" placeholder="GST %" value={r.gst} onChange={(e) => setRow(i, "gst", e.target.value)} />}
                  {!making && <Input aria-label={`HSN of ${r.product.name}`} inputMode="numeric" placeholder="HSN" maxLength={8} value={r.hsn} onChange={(e) => setRow(i, "hsn", e.target.value)} />}
                  <span className="text-right text-sm">{rupees(lineTotal(r))}</span>
                  <Button type="button" variant="ghost" size="icon" aria-label={`Remove ${r.product.name}`} onClick={() => setRows((rs) => rs.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4" /></Button>
                </div>
              ))}
            </div>)}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="text-base">{making ? "Cost and save" : "Payment"}</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          {making ? (<div className="space-y-1.5"><Label htmlFor="pnote">Note (optional)</Label><Input id="pnote" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} /></div>) : (
          <div className="grid gap-3 sm:grid-cols-[1fr_9rem_2fr]">
            <div className="space-y-1.5"><Label htmlFor="ppaid">Paid now (rupees)</Label><Input id="ppaid" inputMode="decimal" value={paid} placeholder="0" onChange={(e) => setPaid(e.target.value)} /></div>
            <div className="space-y-1.5"><Label htmlFor="pmeth">Paid by</Label>
              <Select value={method} onValueChange={setMethod}><SelectTrigger id="pmeth" className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="cash">Cash</SelectItem><SelectItem value="upi">UPI</SelectItem><SelectItem value="card">Card</SelectItem><SelectItem value="bank">Bank</SelectItem></SelectContent></Select></div>
            <div className="space-y-1.5"><Label htmlFor="pnote">Note (optional)</Label><Input id="pnote" value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} /></div>
          </div>
          )}
          {!making && <label className="flex items-center gap-2 text-sm"><Checkbox checked={inclusive} onCheckedChange={(v) => setInclusive(v === true)} aria-label="Cost includes GST" />The costs I typed already include GST (untick if GST is added on top)</label>}
          <label className="flex items-center gap-2 text-sm"><Checkbox checked={updateCost} onCheckedChange={(v) => setUpdateCost(v === true)} aria-label="Update cost price" />Update each product's {making ? "production cost" : "purchase price"} to this entry's cost (used for profit)</label>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
            <p className="text-sm" data-testid="purchase-summary">{making ? <>Production cost of this batch <b>{rupees(total)}</b></> : <>Total <b>{rupees(total)}</b>{gstTotal > 0 && <> (GST <b data-testid="purchase-gst">{rupees(gstTotal)}</b>)</>} · Paid <b>{rupees(Number.isNaN(paidPaise) ? 0 : paidPaise)}</b> · <span className={due > 0 ? "text-destructive" : ""}>{due < 0 ? "Paid more than the total" : `Still to pay ${rupees(due)}`}</span></>}</p>
            <LoadingButton type="submit" isLoading={create.isPending} disabled={rows.length === 0}loadingText="Saving..." >{making ? "Save production" : "Save purchase"}</LoadingButton>
          </div>
          {!making && blocked && <p className="text-xs text-amber-700 dark:text-amber-400" data-testid="itc-blocked">GST on this bill cannot be claimed back as input credit unless the supplier has a GSTIN. Choose a supplier that has one.</p>}
          {!making && due > 0 && supplier === NONE && rows.length > 0 && <p className="flex items-center gap-1 text-xs text-destructive"><X className="h-3 w-3" />Choose a supplier for the part you have not paid.</p>}
        </CardContent>
      </Card>
      {!making && <SupplierFormDialog open={adding} onClose={() => setAdding(false)} onSaved={(s) => setSupplier(s.id)} />}
    </form>
  );
}
