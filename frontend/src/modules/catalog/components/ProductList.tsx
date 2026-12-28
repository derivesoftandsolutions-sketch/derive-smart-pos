"use client";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Pencil, Plus, QrCode as QrIcon } from "lucide-react";
import { toast } from "sonner";
import { useScanner } from "@/hooks/useScanner";
import { QrLabelDialog } from "@/components/shared/qr/QrLabelDialog";
import type { Product } from "@/types";
import { rupees } from "@/lib/utils";
import { useAuth } from "@/store/auth.store";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { productLabelText } from "./ProductQrPanel";
import { PageHeader } from "@/components/shared/PageHeader";
import { useMasterList } from "@/modules/masters/api";
import type { Brand } from "@/modules/masters/types";
import { PAGE_SIZE, findByScan, scanCode, useCategories, useProducts, useToggleProduct, type ProductFilters } from "../api";

const ALL = "all";

export function ProductList() {
  const canEdit = useAuth((s) => s.can("catalog.edit"));
  const [f, setF] = useState<ProductFilters>({ q: "", category: "", brand: "", low: false, hidden: false, offset: 0 });
  const set = (patch: Partial<ProductFilters>) => setF((cur) => ({ ...cur, offset: 0, ...patch }));
  const list = useProducts(f);
  const categories = useCategories("1");
  const brands = useMasterList("brands", "1");
  const toggle = useToggleProduct();
  const total = list.data?.total ?? 0;
  const router = useRouter();
  const [labelFor, setLabelFor] = useState<Product | null>(null);

  // a hand scanner read a code: open that product
  useScanner(async (code) => {
    try {
      const found = await findByScan(code);
      if (!found) return void toast.error(`No product has the code ${code}.`);
      router.push(canEdit ? `/admin/products/edit/${found.id}` : `/admin/products`);
      if (!canEdit) toast.info(`${found.name}: ${found.stock} ${found.unit}`);
    } catch { toast.error("Could not look that code up."); }
  });

  return (
    <>
      <PageHeader title="Products" description="Everything you sell. Hiding a product keeps its old bills.">
        {canEdit && <Button asChild><Link href="/admin/products/add"><Plus className="mr-2 h-4 w-4" />Add product</Link></Button>}
      </PageHeader>

      <div className="mb-4 flex flex-wrap items-end gap-3">
        <Input className="w-64" placeholder="Search name, code or barcode" value={f.q} onChange={(e) => set({ q: e.target.value })} />
        <Select value={f.category || ALL} onValueChange={(v) => set({ category: v === ALL ? "" : v })}>
          <SelectTrigger className="w-44" aria-label="Category filter"><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value={ALL}>All categories</SelectItem><SelectItem value="none">No category</SelectItem>
            {categories.data?.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}</SelectContent>
        </Select>
        <Select value={f.brand || ALL} onValueChange={(v) => set({ brand: v === ALL ? "" : v })}>
          <SelectTrigger className="w-44" aria-label="Brand filter"><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value={ALL}>All brands</SelectItem><SelectItem value="none">No brand</SelectItem>
            {(brands.data as Brand[] | undefined)?.map((b) => <SelectItem key={b.id} value={b.id}>{b.name}</SelectItem>)}</SelectContent>
        </Select>
        <div className="flex items-center gap-2"><Switch id="low" checked={f.low} onCheckedChange={(v) => set({ low: v })} /><Label htmlFor="low" className="text-sm">Low stock only</Label></div>
        <div className="flex items-center gap-2"><Switch id="hid" checked={f.hidden} onCheckedChange={(v) => set({ hidden: v })} /><Label htmlFor="hid" className="text-sm">Show hidden</Label></div>
      </div>

      <Card><CardContent className="p-0">
        <Table>
          <TableHeader><TableRow>
            <TableHead>Name</TableHead><TableHead>Category</TableHead><TableHead>Brand</TableHead>
            <TableHead className="text-right">Price</TableHead><TableHead className="text-right">GST</TableHead><TableHead className="text-right">Stock</TableHead>
            <TableHead className="w-20 text-right">Active</TableHead><TableHead className="w-24" />
          </TableRow></TableHeader>
          <TableBody>
            {list.isLoading && <TableRow><TableCell colSpan={8}><Skeleton className="h-6 w-full" /></TableCell></TableRow>}
            {list.data?.products.map((p) => (
              <TableRow key={p.id} className={p.is_active ? "" : "opacity-60"}>
                <TableCell><div className="flex items-center gap-3">
                  {p.image_url ? /* eslint-disable-next-line @next/next/no-img-element */ <img src={p.image_url} alt="" className="h-10 w-10 rounded object-cover" /> : <div className="h-10 w-10 rounded bg-muted" />}
                  <div><div className="font-medium">{p.name}</div>{(p.code || p.barcode) && <div className="text-xs text-muted-foreground">{[p.code, p.barcode].filter(Boolean).join(" · ")}</div>}</div></div></TableCell>
                <TableCell>{p.category_name || "–"}</TableCell><TableCell>{p.brand_name || "–"}</TableCell>
                <TableCell className="text-right">{rupees(p.price_paise)}
                  {p.discount_bp > 0 && <div className="text-xs text-muted-foreground"><s>{rupees(p.mrp_paise ?? 0)}</s> · {p.discount_bp / 100}% off</div>}
                  {p.margin_paise !== null && <div className={`text-xs ${p.margin_paise < 0 ? "text-destructive" : "text-muted-foreground"}`}>Profit {rupees(p.margin_paise)}</div>}</TableCell><TableCell className="text-right">{p.gst_rate}%</TableCell>
                <TableCell className="text-right">{p.track_stock ? <>{p.stock} {p.unit} {p.out_of_stock ? <Badge variant="destructive">Out</Badge> : p.low_stock ? <Badge variant="secondary">Low</Badge> : null}</> : "–"}</TableCell>
                <TableCell className="text-right"><Switch checked={p.is_active} disabled={!canEdit} onCheckedChange={() => toggle.mutate(p)} aria-label={`Active: ${p.name}`} /></TableCell>
                <TableCell className="whitespace-nowrap text-right">
                  {scanCode(p) && <Button variant="ghost" size="icon" aria-label={`QR label ${p.name}`} onClick={() => setLabelFor(p)}><QrIcon className="h-4 w-4" /></Button>}
                  {canEdit && <Button asChild variant="ghost" size="icon" aria-label={`Edit ${p.name}`}><Link href={`/admin/products/edit/${p.id}`}><Pencil className="h-4 w-4" /></Link></Button>}
                </TableCell>
              </TableRow>
            ))}
            {!list.isLoading && total === 0 && <TableRow><TableCell colSpan={8} className="py-8 text-center text-muted-foreground">No products found.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent></Card>

      {labelFor && <QrLabelDialog open onOpenChange={(o) => !o && setLabelFor(null)} value={scanCode(labelFor)} {...productLabelText(labelFor)} />}

      {total > PAGE_SIZE && (
        <div className="mt-4 flex items-center justify-between text-sm text-muted-foreground">
          <span>{f.offset + 1} to {Math.min(f.offset + PAGE_SIZE, total)} of {total}</span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={f.offset === 0} onClick={() => setF({ ...f, offset: Math.max(0, f.offset - PAGE_SIZE) })}>Previous</Button>
            <Button variant="outline" size="sm" disabled={f.offset + PAGE_SIZE >= total} onClick={() => setF({ ...f, offset: f.offset + PAGE_SIZE })}>Next</Button>
          </div>
        </div>
      )}
    </>
  );
}
