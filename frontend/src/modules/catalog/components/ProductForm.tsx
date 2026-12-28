"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/store/auth.store";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ImagePicker, type PickerImage } from "@/components/shared/ImagePicker";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { PageHeader } from "@/components/shared/PageHeader";
import { priceView, toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { useMasterList } from "@/modules/masters/api";
import type { Brand, Tax, Unit } from "@/modules/masters/types";
import { useBusiness } from "@/modules/store/api";
import type { Product } from "@/types";
import { uploadImages, useCatalogSettings, useCategories, useProduct, useSaveProduct } from "../api";
import { ProductImages } from "./ProductImages";
import { ProductQrPanel } from "./ProductQrPanel";
import { StockPanel } from "./StockPanel";

const NONE = "none";
interface Values {
  name: string; code: string; barcode: string; category_id: string; brand_id: string; unit: string; price: string; cost: string; mrp: string; tax_id: string;
  tax_inclusive: boolean; hsn: string; track_stock: boolean; reorder: string; stock: string;
}
const BLANK: Values = { name: "", code: "", barcode: "", category_id: NONE, brand_id: NONE, unit: "pcs", price: "", cost: "", mrp: "", tax_id: NONE, tax_inclusive: true, hsn: "", track_stock: true, reorder: "", stock: "" };

const rupeeText = (paise: number) => `${Math.floor(paise / 100)}.${String(paise % 100).padStart(2, "0")}`;
const toForm = (p: Product): Values => ({
  name: p.name, code: p.code, barcode: p.barcode, category_id: p.category_id || NONE, brand_id: p.brand_id || NONE, unit: p.unit, price: rupeeText(p.price_paise), cost: p.cost_paise === null ? "" : rupeeText(p.cost_paise), mrp: p.mrp_paise === null ? "" : rupeeText(p.mrp_paise),
  tax_id: p.tax_id || NONE, tax_inclusive: p.tax_inclusive, hsn: p.hsn, track_stock: p.track_stock, reorder: p.reorder, stock: "",
});

export function ProductForm({ id }: { id?: string }) {
  const router = useRouter();
  const editing = !!id;
  const item = useProduct(id);
  const save = useSaveProduct(id);
  const categories = useCategories("1");
  const brands = useMasterList("brands", "1");
  const units = useMasterList("units", "1");
  const taxes = useMasterList("taxes", "1");
  const canEdit = useAuth((s) => s.can("catalog.edit"));
  const [v, setV] = useState<Values>(BLANK);
  const [autoQr, setAutoQr] = useState(true);
  const settings = useCatalogSettings();
  const autoCode = settings.data?.item_code_auto ?? false;
  // pictures chosen before the product exists are kept here and uploaded right after it is saved
  const [pending, setPending] = useState<(PickerImage & { file: File })[]>([]);
  const addPending = (files: File[]) => setPending((cur) => [...cur, ...files.map((file, i) => ({ id: `${Date.now()}-${cur.length + i}`, url: URL.createObjectURL(file), primary: cur.length + i === 0, file }))]);
  const removePending = (rid: string) => setPending((cur) => { const left = cur.filter((x) => x.id !== rid); return left.map((x, i) => ({ ...x, primary: left.some((y) => y.primary) ? x.primary : i === 0 })); });
  const primaryPending = (rid: string) => setPending((cur) => cur.map((x) => ({ ...x, primary: x.id === rid })));

  useEffect(() => { if (item.data) setV(toForm(item.data)); }, [item.data]);
  const set = <K extends keyof Values>(k: K, value: Values[K]) => setV((cur) => ({ ...cur, [k]: value }));
  const p = item.data;
  // the product's current brand, tax or unit stays selectable even if it was hidden later
  const unitList = (units.data as Unit[] | undefined) ?? [];
  const biz = useBusiness();
  const pv = priceView(toPaise(v.price), toPaise(v.cost), toPaise(v.mrp));
  const unitLocked = editing && !!p && p.stock_milli !== 0;

  function pickTax(taxId: string) {
    set("tax_id", taxId);
    const t = (taxes.data as Tax[] | undefined)?.find((x) => x.id === taxId);
    if (t?.hsn && !v.hsn) set("hsn", t.hsn); // a tax rate that carries an HSN fills the empty HSN field
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const body: Record<string, unknown> = {
      name: v.name, code: v.code, barcode: v.barcode, category_id: v.category_id === NONE ? "" : v.category_id, brand_id: v.brand_id === NONE ? "" : v.brand_id,
      price: v.price, cost: v.cost, mrp: v.mrp, tax_id: v.tax_id === NONE ? "" : v.tax_id, tax_inclusive: v.tax_inclusive, hsn: v.hsn, track_stock: v.track_stock, reorder: v.reorder,
    };
    if (!unitLocked) body.unit = v.unit;
    if (!editing && v.stock) body.stock = v.stock;
    if (!editing && autoQr && !v.barcode.trim()) body.auto_barcode = true;
    if (!editing && autoCode) delete body.code; // the server makes the code
    let saved: { product: Product };
    try { saved = await save.mutateAsync(body); } catch { return; } // the error toast was shown by the save hook
    toast.success(editing ? "Product saved" : "Product added");
    if (!editing && pending.length) {
      const ordered = [...pending].sort((a, b) => Number(b.primary) - Number(a.primary)); // the primary goes first so it becomes primary
      const failed = await uploadImages(saved.product.id, ordered.map((x) => x.file));
      if (failed) { toast.error(`${failed} picture${failed > 1 ? "s were" : " was"} not uploaded. Add again here.`); router.push(`/admin/products/edit/${saved.product.id}`); return; }
    }
    // a new product with a QR opens on its edit page so the label can be printed straight away
    router.push(!editing && body.auto_barcode ? `/admin/products/edit/${saved.product.id}` : "/admin/products");
  }

  const pickList = (value: string, onChange: (x: string) => void, id: string, noneLabel: string, rows: { id: string; name: string }[] | undefined, current?: { id: string; name: string }) => (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id} className="w-full"><SelectValue /></SelectTrigger>
      <SelectContent>
        <SelectItem value={NONE}>{noneLabel}</SelectItem>
        {current && !rows?.some((r) => r.id === current.id) && <SelectItem value={current.id}>{current.name} (hidden)</SelectItem>}
        {rows?.map((r) => <SelectItem key={r.id} value={r.id}>{r.name}</SelectItem>)}
      </SelectContent>
    </Select>
  );

  return (
    <>
      <PageHeader title={editing ? "Edit product" : "Add product"} />
      {editing && item.isError ? <p className="text-sm text-destructive">This product was not found.</p> : (
        <div className="grid gap-6 xl:grid-cols-5">
          <Card className="xl:col-span-3"><CardContent className="pt-6">
            <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2 sm:col-span-2"><Label htmlFor="name">Product name</Label><Input id="name" value={v.name} onChange={(e) => set("name", e.target.value)} required /></div>
              <div className="space-y-2 sm:col-span-2">
                <Label>Pictures</Label>
                {editing && p ? <ProductImages product={p} canEdit={canEdit} /> : <ImagePicker images={pending} onAdd={addPending} onRemove={removePending} onMakePrimary={primaryPending} />}
              </div>
              <div className="space-y-2">
                <Label htmlFor="code">Item code{autoCode ? "" : " (optional)"}</Label>
                {autoCode
                  ? <><Input id="code" value={editing ? v.code : settings.data?.next_item_code ?? ""} readOnly className="bg-muted" /><p className="text-xs text-muted-foreground">Made automatically. Change the pattern in Store Settings.</p></>
                  : <Input id="code" value={v.code} onChange={(e) => set("code", e.target.value)} />}
              </div>
              <div className="space-y-2"><Label htmlFor="barcode">Barcode (optional)</Label><Input id="barcode" value={v.barcode} onChange={(e) => set("barcode", e.target.value)} /></div>
              {!editing && !v.barcode.trim() && (
                <div className="flex items-center gap-2 sm:col-span-2"><Switch id="autoqr" checked={autoQr} onCheckedChange={setAutoQr} /><Label htmlFor="autoqr">Make a QR code for this product (scan it at the counter)</Label></div>
              )}
              <div className="space-y-2"><Label htmlFor="category">Category</Label>{pickList(v.category_id, (x) => set("category_id", x), "category", "No category", categories.data, p?.category_id ? { id: p.category_id, name: p.category_name } : undefined)}</div>
              <div className="space-y-2"><Label htmlFor="brand">Brand</Label>{pickList(v.brand_id, (x) => set("brand_id", x), "brand", "No brand", brands.data as Brand[] | undefined, p?.brand_id ? { id: p.brand_id, name: p.brand_name } : undefined)}</div>
              <div className="space-y-2">
                <Label htmlFor="unit">Unit</Label>
                <Select value={v.unit} onValueChange={(x) => set("unit", x)} disabled={unitLocked}>
                  <SelectTrigger id="unit" className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {p && !unitList.some((u) => u.code === p.unit) && <SelectItem value={p.unit}>{p.unit} (hidden)</SelectItem>}
                    {unitList.map((u) => <SelectItem key={u.code} value={u.code}>{u.name} ({u.code})</SelectItem>)}
                  </SelectContent>
                </Select>
                {unitLocked && <p className="text-xs text-muted-foreground">Bring the stock to zero to change the unit.</p>}
              </div>
              <div className="space-y-2"><Label htmlFor="cost">{biz.costLabel} (₹)</Label><Input id="cost" inputMode="decimal" placeholder={biz.maker ? "what it costs you to make one unit" : "what you pay per unit"} value={v.cost} onChange={(e) => set("cost", e.target.value)} />
                <p className="text-xs text-muted-foreground">Only you and managers see this. Selling price minus this is your profit.</p></div>
              <div className="space-y-2"><Label htmlFor="mrp">MRP (₹)</Label><Input id="mrp" inputMode="decimal" placeholder="printed on the pack" value={v.mrp} onChange={(e) => set("mrp", e.target.value)} />
                <p className="text-xs text-muted-foreground">Shows the customer how much they save.</p></div>
              <div className="space-y-2 sm:col-span-2"><Label htmlFor="price">Selling price (₹)</Label><Input id="price" inputMode="decimal" placeholder="49.50" value={v.price} onChange={(e) => set("price", e.target.value)} required />
                <p className="text-xs text-muted-foreground">Set this after counting all your costs: {biz.maker ? "raw material, electricity, labour, packing and marketing" : "purchase, transport, packing and marketing"}. Your profit is worked out from it.</p></div>
              {(pv.margin !== null || pv.discountPct > 0 || pv.aboveMrp) && (
                <div className="rounded-lg border bg-muted/40 p-3 text-sm sm:col-span-2" data-testid="price-preview">
                  {pv.margin !== null && <p className={pv.loss ? "font-medium text-destructive" : ""}>{pv.loss ? "You lose" : "You earn"} <b>{rupees(Math.abs(pv.margin))}</b> on each {v.unit} ({pv.marginPct}% of the selling price){pv.loss ? `. The selling price is below your ${biz.costWord}.` : "."}</p>}
                  {pv.discountPct > 0 && <p>Customer sees <b>{pv.discountPct}% off</b> the MRP.</p>}
                  {pv.aboveMrp && <p className="font-medium text-destructive">The selling price cannot be above the MRP.</p>}
                </div>
              )}
              <div className="space-y-2"><Label htmlFor="tax">Tax rate</Label>{pickList(v.tax_id, pickTax, "tax", "No tax (0%)", (taxes.data as Tax[] | undefined)?.map((t) => ({ id: t.id, name: t.name })), p?.tax_id ? { id: p.tax_id, name: p.tax_name } : undefined)}</div>
              <div className="space-y-2"><Label htmlFor="hsn">HSN code (optional)</Label><Input id="hsn" value={v.hsn} onChange={(e) => set("hsn", e.target.value)} placeholder="4, 6 or 8 digits" /></div>
              <div className="flex items-center gap-2 sm:col-span-2"><Switch id="incl" checked={v.tax_inclusive} onCheckedChange={(x) => set("tax_inclusive", x)} /><Label htmlFor="incl">The selling price already includes GST</Label></div>
              <div className="flex items-center gap-2 sm:col-span-2"><Switch id="track" checked={v.track_stock} onCheckedChange={(x) => set("track_stock", x)} /><Label htmlFor="track">Count stock for this product</Label></div>
              {v.track_stock && (
                <>
                  <div className="space-y-2"><Label htmlFor="reorder">Low-stock level (optional)</Label><Input id="reorder" inputMode="decimal" placeholder="shop default" value={v.reorder} onChange={(e) => set("reorder", e.target.value)} /></div>
                  {!editing && <div className="space-y-2"><Label htmlFor="stock">Opening stock</Label><Input id="stock" inputMode="decimal" value={v.stock} onChange={(e) => set("stock", e.target.value)} /></div>}
                </>
              )}
              <div className="flex gap-2 sm:col-span-2">
                <LoadingButton type="submit" isLoading={save.isPending}>Save</LoadingButton>
                <Button type="button" variant="outline" onClick={() => router.push("/admin/products")}>Cancel</Button>
              </div>
            </form>
          </CardContent></Card>
          {editing && p && <div className="space-y-6 xl:col-span-2"><ProductQrPanel product={p} canEdit={canEdit} />{p.track_stock && <StockPanel product={p} />}</div>}
        </div>
      )}
    </>
  );
}
