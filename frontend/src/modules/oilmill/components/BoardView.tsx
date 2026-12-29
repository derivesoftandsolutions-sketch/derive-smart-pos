"use client";
import { useState } from "react";
import { ArrowDown, ArrowUp, History } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { showQty, useOilSettings } from "../api";
import { type BoardRow, useBoard, useBoardHistory, useSetBoard } from "../boardApi";
import { type Picked, ProductPick } from "./ProductPick";

/** Today's rate of each bulk oil. Changing it also changes the oil's selling price, and every change is kept. */
export function BoardView() {
  const s = useOilSettings();
  const board = useBoard();
  const set = useSetBoard();
  const [edit, setEdit] = useState<{ row: BoardRow | null } | null>(null);
  const [hist, setHist] = useState<BoardRow | null>(null);
  const [oil, setOil] = useState<Picked | null>(null);
  const [price, setPrice] = useState("");
  const history = useBoardHistory(hist?.product.id ?? null);
  if (s.data && (!s.data.allowed || !s.data.enabled)) return <p className="text-sm text-muted-foreground">Switch the oil mill on from the Batches page first.</p>;
  const open = (row: BoardRow | null) => { setEdit({ row }); setOil(null); setPrice(row ? String(row.price_paise / 100) : ""); };
  async function save(e: React.FormEvent) {
    e.preventDefault();
    const p = toPaise(price), id = edit?.row?.product.id ?? oil?.id;
    if (!p || !id) return void toast.error("Choose the oil and enter its price per litre or kg.");
    try { await set.mutateAsync({ product_id: id, price_paise: p }); toast.success("Board price saved"); setEdit(null); } catch { /* shown */ }
  }
  return (
    <div className="space-y-4" data-testid="board">
      <div className="flex justify-end"><Button onClick={() => open(null)} data-testid="new-board">Add an oil to the board</Button></div>
      <Card><CardContent className="p-0">
        {!board.data ? <Skeleton className="h-24 w-full" /> : board.data.items.length === 0 ? <p className="p-6 text-sm text-muted-foreground">No oils on the board yet. Add the bulk oils you sell loose or fill into packs.</p> : (
          <Table data-testid="board-table"><TableHeader><TableRow><TableHead>Oil</TableHead><TableHead className="text-right">Rate per unit</TableHead><TableHead>Changed</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>{board.data.items.map((r) => {
              const up = r.previous_paise !== null && r.price_paise > r.previous_paise, down = r.previous_paise !== null && r.price_paise < r.previous_paise;
              return (
                <TableRow key={r.product.id}>
                  <TableCell>{r.product.name}<div className="text-xs text-muted-foreground">{showQty(r.product.stock_milli)} {r.product.unit} in stock</div></TableCell>
                  <TableCell className="text-right text-lg font-semibold">{rupees(r.price_paise)}<span className="ml-1 text-xs font-normal text-muted-foreground">/ {r.product.unit}</span>
                    {up && <ArrowUp className="ml-1 inline h-4 w-4 text-red-600" aria-label="went up" />}{down && <ArrowDown className="ml-1 inline h-4 w-4 text-emerald-600" aria-label="went down" />}
                    {r.previous_paise !== null && <div className="text-xs font-normal text-muted-foreground">was {rupees(r.previous_paise)}</div>}</TableCell>
                  <TableCell className="text-sm text-muted-foreground">{new Date(r.at).toLocaleDateString("en-IN")}</TableCell>
                  <TableCell className="space-x-1 text-right"><Button size="sm" onClick={() => open(r)}>Change</Button><Button size="sm" variant="ghost" aria-label={`History of ${r.product.name}`} onClick={() => setHist(r)}><History className="h-4 w-4" /></Button></TableCell></TableRow>); })}</TableBody></Table>)}
      </CardContent></Card>
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-md" data-testid="board-dialog">
          <DialogHeader><DialogTitle>{edit?.row ? `Rate of ${edit.row.product.name}` : "Add an oil to the board"}</DialogTitle><DialogDescription>This also sets the oil's selling price at the till.</DialogDescription></DialogHeader>
          <form onSubmit={save} className="space-y-4">
            {!edit?.row && <ProductPick label="Bulk oil" value={oil} onChange={setOil} testId="bpick" />}
            <div className="space-y-2"><Label htmlFor="b-price">Price per litre or kg (₹)</Label><Input id="b-price" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} /></div>
            <LoadingButton type="submit" isLoading={set.isPending} className="w-full" data-testid="board-save">Save</LoadingButton>
          </form>
        </DialogContent>
      </Dialog>
      <Dialog open={!!hist} onOpenChange={(o) => !o && setHist(null)}>
        <DialogContent className="sm:max-w-md" data-testid="board-history"><DialogHeader><DialogTitle>{hist?.product.name}: past rates</DialogTitle><DialogDescription>Newest first.</DialogDescription></DialogHeader>
          <ul className="space-y-1 text-sm">{(history.data?.items ?? []).map((h, i) => <li key={i} className="flex justify-between border-b py-1"><span>{new Date(h.at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</span><b>{rupees(h.price_paise)}</b></li>)}</ul></DialogContent>
      </Dialog>
    </div>
  );
}
