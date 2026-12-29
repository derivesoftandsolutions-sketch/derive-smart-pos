"use client";
import { useState } from "react";
import { AlertTriangle, Plus } from "lucide-react";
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
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { type Material, useMaterialAction, useMaterialMoves, useMaterials } from "../packApi";
import { useOilSettings } from "../api";

type Mode = { m: "new" } | { m: "edit" | "receive" | "adjust" | "moves"; row: Material } | null;
const whole = (t: string) => (/^\d+$/.test(t.trim()) ? Number(t) : null);

export function MaterialsView() {
  const s = useOilSettings();
  const [q, setQ] = useState("");
  const [hidden, setHidden] = useState(false);
  const [mode, setMode] = useState<Mode>(null);
  const list = useMaterials(q, hidden);
  if (s.data && (!s.data.allowed || !s.data.enabled)) return <p className="text-sm text-muted-foreground">Switch the oil mill on from the Batches page first.</p>;
  const rows = list.data?.items ?? [];
  return (
    <div className="space-y-4" data-testid="materials">
      {rows.some((r) => r.low) && !hidden && <div className="flex items-center gap-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900" data-testid="low-banner"><AlertTriangle className="h-4 w-4" />{rows.filter((r) => r.low).length} packing item(s) are running low.</div>}
      <div className="flex flex-wrap items-center gap-3">
        <Input className="w-64" aria-label="Search materials" placeholder="Search name or maker" value={q} onChange={(e) => setQ(e.target.value)} />
        <div className="flex items-center gap-2"><Switch id="mhid" checked={hidden} onCheckedChange={setHidden} /><Label htmlFor="mhid">Show hidden</Label></div>
        <Button className="ml-auto" onClick={() => setMode({ m: "new" })} data-testid="new-material"><Plus className="mr-2 h-4 w-4" />New material</Button>
      </div>
      <Card><CardContent className="p-0">
        {!list.data ? <Skeleton className="h-32 w-full" /> : rows.length === 0 ? <p className="p-6 text-sm text-muted-foreground">Nothing here yet.</p> : (
          <Table data-testid="material-table"><TableHeader><TableRow><TableHead>Item</TableHead><TableHead className="text-right">In stock</TableHead><TableHead className="text-right">Alert at</TableHead><TableHead className="text-right">Cost each</TableHead><TableHead /></TableRow></TableHeader>
            <TableBody>{rows.map((r) => (
              <TableRow key={r.id}>
                <TableCell>{r.name}{r.low && <Badge variant="destructive" className="ml-2">Low</Badge>}<div className="text-xs text-muted-foreground">{[r.kind, r.size_label, r.maker].filter(Boolean).join(" · ")}</div></TableCell>
                <TableCell className="text-right tabular-nums">{r.stock}</TableCell><TableCell className="text-right tabular-nums">{r.alert_at}</TableCell><TableCell className="text-right">{rupees(r.unit_cost_paise)}</TableCell>
                <TableCell className="space-x-1 text-right">
                  <Button size="sm" onClick={() => setMode({ m: "receive", row: r })}>Add stock</Button>
                  <Button size="sm" variant="outline" onClick={() => setMode({ m: "adjust", row: r })}>Adjust</Button>
                  <Button size="sm" variant="ghost" onClick={() => setMode({ m: "moves", row: r })}>History</Button>
                  <Button size="sm" variant="ghost" onClick={() => setMode({ m: "edit", row: r })}>Edit</Button></TableCell></TableRow>))}</TableBody></Table>)}
      </CardContent></Card>
      <MaterialDialog mode={mode} onClose={() => setMode(null)} />
    </div>
  );
}

function MaterialDialog({ mode, onClose }: { mode: Mode; onClose: () => void }) {
  const act = useMaterialAction();
  const row = mode && mode.m !== "new" ? mode.row : null;
  const [f, setF] = useState({ name: "", kind: "bottle", size: "", maker: "", alert: "", qty: "", cost: "", delta: "", note: "" });
  const [seen, setSeen] = useState<Mode>(null);
  if (mode !== seen) {   // fill the form when a different dialog opens
    setSeen(mode);
    setF({ name: row?.name ?? "", kind: row?.kind ?? "bottle", size: row?.size_label ?? "", maker: row?.maker ?? "", alert: row ? String(row.alert_at) : "", qty: "", cost: "", delta: "", note: "" });
  }
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  const moves = useMaterialMoves(mode?.m === "moves" ? row!.id : null);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!mode) return;
    try {
      if (mode.m === "new" || mode.m === "edit") {
        const alert = f.alert.trim() ? whole(f.alert) : 0;
        if (alert === null) return void toast.error("Alert level is a whole number.");
        await act.mutateAsync({ kind: mode.m === "new" ? "create" : "update", id: row?.id, body: { name: f.name, kind: f.kind, size_label: f.size, maker: f.maker, alert_at: alert } });
      } else if (mode.m === "receive") {
        const qty = whole(f.qty), cost = f.cost.trim() ? toPaise(f.cost) : undefined;
        if (!qty || cost === null) return void toast.error("Enter how many pieces came in, and the cost of one if you know it.");
        await act.mutateAsync({ kind: "receive", id: row!.id, body: { qty, ...(cost !== undefined ? { unit_cost_paise: cost } : {}), note: f.note } });
      } else if (mode.m === "adjust") {
        const d = /^-?\d+$/.test(f.delta.trim()) ? Number(f.delta) : 0;
        if (!d || !f.note.trim()) return void toast.error("Enter the change (like -5) and the reason.");
        await act.mutateAsync({ kind: "adjust", id: row!.id, body: { delta: d, note: f.note } });
      }
      toast.success("Saved"); onClose();
    } catch { /* the hook showed the error */ }
  }
  const title = !mode ? "" : mode.m === "new" ? "New packing material" : mode.m === "edit" ? `Edit ${row!.name}` : mode.m === "receive" ? `Add stock: ${row!.name}` : mode.m === "adjust" ? `Adjust stock: ${row!.name}` : `History: ${row!.name}`;
  return (
    <Dialog open={!!mode} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg" data-testid="material-dialog">
        <DialogHeader><DialogTitle>{title}</DialogTitle><DialogDescription>{mode?.m === "adjust" ? "Use a minus for breakages or loss. A reason is needed." : "Bottles and cans are counted in pieces."}</DialogDescription></DialogHeader>
        {mode?.m === "moves" ? (
          <ul className="space-y-1 text-sm" data-testid="material-moves">{(moves.data?.items ?? []).map((m) => <li key={m.id} className="flex justify-between border-b py-1"><span>{new Date(m.at).toLocaleDateString("en-IN")} · {m.reason}{m.note && ` · ${m.note}`}</span><span className="tabular-nums">{m.delta > 0 ? "+" : ""}{m.delta} → {m.after}</span></li>)}</ul>
        ) : (
          <form onSubmit={submit} className="space-y-3">
            {(mode?.m === "new" || mode?.m === "edit") && <>
              <div className="space-y-2"><Label htmlFor="m-name">Name</Label><Input id="m-name" maxLength={120} value={f.name} onChange={set("name")} /></div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-2"><Label>Kind</Label><Select value={f.kind} onValueChange={(v) => setF((x) => ({ ...x, kind: v }))}><SelectTrigger aria-label="Kind"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="bottle">Bottle</SelectItem><SelectItem value="can">Can</SelectItem><SelectItem value="other">Other</SelectItem></SelectContent></Select></div>
                <div className="space-y-2"><Label htmlFor="m-size">Size</Label><Input id="m-size" placeholder="500 ml" maxLength={30} value={f.size} onChange={set("size")} /></div>
                <div className="space-y-2"><Label htmlFor="m-maker">Maker</Label><Input id="m-maker" maxLength={120} value={f.maker} onChange={set("maker")} /></div>
                <div className="space-y-2"><Label htmlFor="m-alert">Warn me at</Label><Input id="m-alert" inputMode="numeric" placeholder="20" value={f.alert} onChange={set("alert")} /></div>
              </div>
              {mode.m === "edit" && <div className="flex items-center gap-2"><Switch id="m-act" checked={row!.is_active} onCheckedChange={(on) => act.mutate({ kind: "update", id: row!.id, body: { is_active: on } }, { onSuccess: onClose })} /><Label htmlFor="m-act">In use (turn off to hide it)</Label></div>}
            </>}
            {mode?.m === "receive" && <div className="grid grid-cols-2 gap-3"><div className="space-y-2"><Label htmlFor="m-qty">Pieces received</Label><Input id="m-qty" inputMode="numeric" value={f.qty} onChange={set("qty")} /></div><div className="space-y-2"><Label htmlFor="m-cost">Cost of one (₹)</Label><Input id="m-cost" inputMode="decimal" value={f.cost} onChange={set("cost")} /></div></div>}
            {mode?.m === "adjust" && <div className="space-y-2"><Label htmlFor="m-delta">Change in pieces</Label><Input id="m-delta" inputMode="numeric" placeholder="-5" value={f.delta} onChange={set("delta")} /></div>}
            {(mode?.m === "receive" || mode?.m === "adjust") && <div className="space-y-2"><Label htmlFor="m-note">{mode.m === "adjust" ? "Reason" : "Note (bill number, supplier)"}</Label><Input id="m-note" maxLength={200} value={f.note} onChange={set("note")} /></div>}
            <LoadingButton type="submit" isLoading={act.isPending} className="w-full" data-testid="material-save">Save</LoadingButton>
          </form>)}
      </DialogContent>
    </Dialog>
  );
}
