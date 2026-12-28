"use client";
import { useState } from "react";
import { Plus } from "lucide-react";
import { toast } from "sonner";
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
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { type ShopState, useCreateShop, useShops } from "../api";
import { STATE_LABEL } from "./OverviewTab";
import { ShopDialog } from "./ShopDialog";

const TONE: Record<ShopState, "default" | "secondary" | "destructive" | "outline"> = { new: "outline", active: "default", expiring: "secondary", grace: "destructive", expired: "destructive", suspended: "destructive" };
const when = (iso: string | null) => (iso ? new Date(iso.length > 10 ? iso : iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "–");

function NewShop({ open, onClose, onMade }: { open: boolean; onClose: () => void; onMade: (id: string) => void }) {
  const create = useCreateShop();
  const [f, setF] = useState({ name: "", owner_name: "", phone: "", email: "", city: "" });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((v) => ({ ...v, [k]: e.target.value }));
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try { const r = await create.mutateAsync(f); toast.success("Shop added. Give them the activation key."); setF({ name: "", owner_name: "", phone: "", email: "", city: "" }); onClose(); onMade(r.shop.id); } catch { /* toast shown */ }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}><DialogContent className="sm:max-w-md" data-testid="new-shop">
      <DialogHeader><DialogTitle>Add a shop</DialogTitle><DialogDescription>It gets an activation key. Plans are given on the next screen.</DialogDescription></DialogHeader>
      <form onSubmit={submit} className="space-y-3">
        <div className="space-y-1.5"><Label htmlFor="sn">Shop name</Label><Input id="sn" value={f.name} onChange={set("name")} autoFocus /></div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5"><Label htmlFor="so">Owner</Label><Input id="so" value={f.owner_name} onChange={set("owner_name")} /></div>
          <div className="space-y-1.5"><Label htmlFor="sp">Mobile</Label><Input id="sp" inputMode="tel" value={f.phone} onChange={set("phone")} /></div>
          <div className="space-y-1.5"><Label htmlFor="se">Email</Label><Input id="se" type="email" value={f.email} onChange={set("email")} /></div>
          <div className="space-y-1.5"><Label htmlFor="sc">City</Label><Input id="sc" value={f.city} onChange={set("city")} /></div>
        </div>
        <LoadingButton type="submit" className="w-full" isLoading={create.isPending} disabled={f.name.trim().length < 2}>Add shop</LoadingButton>
      </form></DialogContent></Dialog>
  );
}

/** Every shop with its plan and end date; open one to manage it. */
export function ShopsTab() {
  const [q, setQ] = useState(""), [state, setState] = useState("all"), [archived, setArchived] = useState(false);
  const [open, setOpen] = useState<string | null>(null), [adding, setAdding] = useState(false);
  const list = useShops(q, state === "all" ? "" : state, archived);
  return (
    <div className="space-y-3" data-testid="console-shops">
      <div className="flex flex-wrap items-center gap-2">
        <Input className="w-64" aria-label="Search shops" placeholder="Search name, owner, mobile, city or key" value={q} onChange={(e) => setQ(e.target.value)} />
        <Select value={state} onValueChange={setState}><SelectTrigger className="w-44" aria-label="Status"><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value="all">All statuses</SelectItem>{(Object.keys(STATE_LABEL) as ShopState[]).map((k) => <SelectItem key={k} value={k}>{STATE_LABEL[k]}</SelectItem>)}</SelectContent></Select>
        <Button variant={archived ? "default" : "outline"} size="sm" onClick={() => setArchived((a) => !a)}>{archived ? "Showing hidden shops" : "Hidden shops"}</Button>
        <Button className="ml-auto" onClick={() => setAdding(true)} data-testid="add-shop"><Plus className="mr-2 h-4 w-4" />Add a shop</Button>
      </div>
      <Card><CardContent className="p-0">{!list.data ? <Skeleton className="h-40 w-full" /> : list.data.length === 0 ? <p className="p-6 text-sm text-muted-foreground">No shops here.</p> : (
        <Table data-testid="shop-table"><TableHeader><TableRow><TableHead>Shop</TableHead><TableHead>Status</TableHead><TableHead>Plan</TableHead><TableHead>Valid until</TableHead><TableHead className="text-right">Paid</TableHead><TableHead>Last seen</TableHead></TableRow></TableHeader>
          <TableBody>{list.data.map((s) => (
            <TableRow key={s.id} className="cursor-pointer" onClick={() => setOpen(s.id)} data-testid="shop-row">
              <TableCell className="font-medium">{s.name}<div className="text-xs font-normal text-muted-foreground">{[s.owner_name, s.city].filter(Boolean).join(" · ")}</div></TableCell>
              <TableCell><Badge variant={TONE[s.state]}>{STATE_LABEL[s.state]}</Badge></TableCell><TableCell>{s.plan || "–"}</TableCell>
              <TableCell>{when(s.ends_on)}{s.days_left !== null && s.days_left >= 0 && s.days_left <= 30 && <div className="text-xs text-muted-foreground">{s.days_left} days</div>}</TableCell>
              <TableCell className="text-right">{rupees(s.paid_paise)}</TableCell><TableCell>{when(s.last_seen_at)}</TableCell></TableRow>))}</TableBody></Table>)}</CardContent></Card>
      <NewShop open={adding} onClose={() => setAdding(false)} onMade={setOpen} />
      <ShopDialog id={open} onClose={() => setOpen(null)} />
    </div>
  );
}
