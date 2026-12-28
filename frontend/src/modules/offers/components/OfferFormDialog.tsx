"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { type Offer, type OfferKind, type Scope, useSaveOffer } from "../api";
import { ScopePicker } from "./ScopePicker";

const BLANK = { name: "", kind: "percent" as OfferKind, percent: "", rupees: "", buy: "2", free: "1", scope: "all" as Scope, ids: [] as string[], starts: "", ends: "" };

/** Make or change an offer. Offers apply on their own at billing, between the start and end dates. */
export function OfferFormDialog({ open, onClose, offer }: { open: boolean; onClose: () => void; offer?: Offer }) {
  const save = useSaveOffer(offer?.id);
  const [v, setV] = useState(BLANK);
  useEffect(() => {
    if (!open) return;
    setV(offer ? { name: offer.name, kind: offer.kind, percent: offer.kind === "percent" ? String(offer.percent_bp / 100) : "", rupees: offer.kind === "amount" ? String(offer.amount_paise / 100) : "",
      buy: String(offer.buy_qty || 2), free: String(offer.free_qty || 1), scope: offer.scope, ids: offer.scope_ids, starts: offer.starts_on ?? "", ends: offer.ends_on ?? "" } : BLANK);
  }, [open, offer]);
  const set = <K extends keyof typeof BLANK>(k: K, x: (typeof BLANK)[K]) => setV((c) => ({ ...c, [k]: x }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const body: Record<string, unknown> = { name: v.name, kind: v.kind, scope: v.scope, starts_on: v.starts, ends_on: v.ends };
    if (v.scope !== "all") body.scope_ids = v.ids;
    if (v.kind === "percent") body.percent = v.percent.trim();
    if (v.kind === "amount") { const p = toPaise(v.rupees); if (!p) return void toast.error("Rupees off: type an amount like 5."); body.amount_paise = p; }
    if (v.kind === "bxgy") { body.buy_qty = Number(v.buy); body.free_qty = Number(v.free); }
    try { await save.mutateAsync(body); } catch { return; }
    toast.success(offer ? "Offer saved" : "Offer created"); onClose();
  }

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg" data-testid="offer-form">
        <DialogHeader><DialogTitle>{offer ? "Change offer" : "New offer"}</DialogTitle><DialogDescription>It applies at billing by itself. If two offers fit one item, the better one is used.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2 sm:col-span-2"><Label htmlFor="oname">Offer name</Label><Input id="oname" value={v.name} maxLength={60} onChange={(e) => set("name", e.target.value)} placeholder="Diwali 10% off" autoFocus /></div>
          <div className="space-y-2"><Label htmlFor="okind">Type</Label>
            <Select value={v.kind} onValueChange={(x) => set("kind", x as OfferKind)}><SelectTrigger id="okind" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="percent">Percent off</SelectItem><SelectItem value="amount">Rupees off each unit</SelectItem><SelectItem value="bxgy">Buy X get Y free</SelectItem></SelectContent></Select></div>
          {v.kind === "percent" && <div className="space-y-2"><Label htmlFor="opct">Percent off</Label><Input id="opct" inputMode="decimal" value={v.percent} onChange={(e) => set("percent", e.target.value)} placeholder="10" /></div>}
          {v.kind === "amount" && <div className="space-y-2"><Label htmlFor="orup">Rupees off each unit</Label><Input id="orup" inputMode="decimal" value={v.rupees} onChange={(e) => set("rupees", e.target.value)} placeholder="5" /></div>}
          {v.kind === "bxgy" && <div className="grid grid-cols-2 gap-2"><div className="space-y-2"><Label htmlFor="obuy">Buy</Label><Input id="obuy" inputMode="numeric" value={v.buy} onChange={(e) => set("buy", e.target.value)} /></div>
            <div className="space-y-2"><Label htmlFor="ofree">Get free</Label><Input id="ofree" inputMode="numeric" value={v.free} onChange={(e) => set("free", e.target.value)} /></div></div>}
          <div className="space-y-2 sm:col-span-2"><Label htmlFor="oscope">Applies to</Label>
            <Select value={v.scope} onValueChange={(x) => { set("scope", x as Scope); set("ids", []); }}><SelectTrigger id="oscope" className="w-full"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="all">Everything</SelectItem><SelectItem value="category">Chosen categories</SelectItem><SelectItem value="product">Chosen products</SelectItem></SelectContent></Select></div>
          <div className="sm:col-span-2"><ScopePicker scope={v.scope} ids={v.ids} known={offer?.scope_names} onChange={(x) => set("ids", x)} /></div>
          <div className="space-y-2"><Label htmlFor="ostart">Starts (optional)</Label><Input id="ostart" type="date" value={v.starts} onChange={(e) => set("starts", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="oend">Ends (optional)</Label><Input id="oend" type="date" value={v.ends} min={v.starts || undefined} onChange={(e) => set("ends", e.target.value)} /></div>
          <div className="sm:col-span-2"><LoadingButton type="submit" className="w-full" isLoading={save.isPending} loadingText="Saving...">{offer ? "Save offer" : "Create offer"}</LoadingButton></div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
