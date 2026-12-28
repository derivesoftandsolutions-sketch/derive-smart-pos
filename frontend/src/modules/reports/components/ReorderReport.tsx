"use client";
import { ClipboardCopy, Download, ShoppingCart } from "lucide-react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { rupees } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { usePurchaseDraft } from "@/store/purchase-draft.store";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { type ReorderGroup, useReorder } from "../api";

const qty = (m: number) => (m / 1000).toLocaleString("en-IN", { maximumFractionDigits: 3 });

/** A plain message to send the supplier: item and how much to bring. */
const message = (g: ReorderGroup) => `Order list${g.supplier === "No supplier yet" ? "" : ` for ${g.supplier}`}:\n${g.rows.map((r) => `${r.name} - ${qty(r.suggest_milli)} ${r.unit}`).join("\n")}`;

/** Items that are running low, grouped by the supplier they were last bought from, with a quantity to buy. */
export function ReorderReport() {
  const q = useReorder();
  const router = useRouter();
  const setDraft = usePurchaseDraft((s) => s.set);
  function startPurchase(g: ReorderGroup) {
    setDraft({ supplierId: g.supplier_id, supplierName: g.supplier, lines: g.rows.map((r) => ({ product_id: r.product_id, name: r.name, unit: r.unit, qty: String(r.suggest_milli / 1000), cost: r.cost_paise ? String(r.cost_paise / 100) : "" })) });
    router.push("/admin/purchases");
  }
  const d = q.data;
  async function copy(g: ReorderGroup) {
    try { await navigator.clipboard.writeText(message(g)); toast.success("Copied. Paste it into WhatsApp."); } catch { toast.error("Could not copy. Select the list and copy it."); }
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="outline" size="sm" asChild><a href="/api/reports/reorder.csv" download data-testid="csv"><Download className="mr-2 h-4 w-4" />Download CSV</a></Button>
        {d && <p className="text-sm text-muted-foreground" data-testid="reorder-total">{d.totals.items} item{d.totals.items === 1 ? "" : "s"} low{d.totals.estimate_paise ? ` · about ${rupees(d.totals.estimate_paise)} to restock` : ""}. Suggested: enough to reach double the alert level.</p>}
      </div>
      {!d && <Skeleton className="h-48 w-full max-w-3xl" />}
      {d && d.groups.length === 0 && <p className="text-sm text-muted-foreground" data-testid="reorder-empty">Nothing is running low.</p>}
      {d?.groups.map((g) => (
        <Card key={g.supplier} data-testid="reorder-group">
          <CardHeader className="flex-row items-center justify-between gap-2 space-y-0"><CardTitle className="text-base">{g.supplier}</CardTitle>
            <div className="flex gap-2"><Button variant="outline" size="sm" onClick={() => copy(g)}><ClipboardCopy className="mr-2 h-4 w-4" />Copy message</Button>
              <Button size="sm" onClick={() => startPurchase(g)} data-testid="start-purchase"><ShoppingCart className="mr-2 h-4 w-4" />Start purchase</Button></div></CardHeader>
          <CardContent>
            <Table>
              <TableHeader><TableRow><TableHead>Item</TableHead><TableHead className="text-right">In stock</TableHead><TableHead className="text-right">Sold in 30 days</TableHead><TableHead className="text-right">Buy</TableHead>{d.totals.estimate_paise !== undefined && <TableHead className="text-right">Estimate</TableHead>}</TableRow></TableHeader>
              <TableBody>{g.rows.map((r) => (
                <TableRow key={r.name} data-testid="reorder-row">
                  <TableCell className="whitespace-normal">{r.name}</TableCell><TableCell className="text-right">{qty(r.stock_milli)} {r.unit}</TableCell><TableCell className="text-right">{qty(r.sold_30d_milli)}</TableCell>
                  <TableCell className="text-right font-semibold">{qty(r.suggest_milli)} {r.unit}</TableCell>
                  {d.totals.estimate_paise !== undefined && <TableCell className="text-right">{r.estimate_paise != null ? rupees(r.estimate_paise) : "—"}</TableCell>}
                </TableRow>))}</TableBody>
            </Table>
          </CardContent>
        </Card>))}
    </div>
  );
}
