"use client";
import { useState } from "react";
import { Gift, Lock, Plus } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useStore } from "@/modules/store/api";
import { useGiftCards, useGiftSettings, useSaveGiftSettings } from "../api";
import { GiftCardDialog, STATE_LABEL } from "./GiftCardDialog";
import { SellGiftCardDialog } from "./SellGiftCardDialog";

/** Gift cards: switch them on, sell one, see what is still owed on cards, open a card to correct or cancel it. */
export function GiftCardsView() {
  const settings = useGiftSettings();
  const save = useSaveGiftSettings();
  const shop = useStore().data?.name ?? "";
  const [q, setQ] = useState("");
  const [state, setState] = useState("all");
  const [open, setOpen] = useState<string | null>(null);
  const [selling, setSelling] = useState(false);
  const s = settings.data;
  const list = useGiftCards(q, state === "all" ? "" : state, !!s?.enabled);
  if (!s) return <Skeleton className="h-64 w-full max-w-2xl" />;
  if (!s.allowed) return <Card className="max-w-xl"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Gift cards are not included in your plan.</p></CardContent></Card>;
  return (
    <div className="space-y-4" data-testid="gift-cards">
      <Card className="max-w-2xl"><CardHeader><CardTitle className="text-base">Gift cards</CardTitle><CardDescription>Sell a card for any amount. The customer spends it on one or more later bills, together with cash, UPI, card or store credit.</CardDescription></CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between gap-3 rounded-md border p-3">
            <div><Label htmlFor="gcon">Sell and accept gift cards</Label><p className="text-xs text-muted-foreground">Off by default. Cards sold are money you owe in goods, not sales: GST is charged when the card is spent.</p></div>
            <Switch id="gcon" checked={s.enabled} disabled={save.isPending} onCheckedChange={(on) => save.mutate({ enabled: on })} />
          </div>
          <div className="space-y-2"><Label>A new card is valid for</Label>
            <Select value={String(s.validity_months)} onValueChange={(v) => save.mutate({ validity_months: Number(v) }, { onSuccess: () => toast.success("Saved") })}>
              <SelectTrigger className="w-56" data-testid="gift-validity"><SelectValue /></SelectTrigger>
              <SelectContent>{[[0, "No end date"], [3, "3 months"], [6, "6 months"], [12, "12 months"], [24, "24 months"]].map(([v, l]) => <SelectItem key={v} value={String(v)}>{l}</SelectItem>)}</SelectContent></Select></div>
        </CardContent></Card>
      {s.enabled && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <Input className="w-64" placeholder="Search code, name or mobile" aria-label="Search gift cards" value={q} onChange={(e) => setQ(e.target.value)} />
            <Select value={state} onValueChange={setState}><SelectTrigger className="w-40" aria-label="Show"><SelectValue /></SelectTrigger>
              <SelectContent><SelectItem value="all">All cards</SelectItem><SelectItem value="active">Active</SelectItem><SelectItem value="empty">Used up</SelectItem><SelectItem value="expired">Ended</SelectItem><SelectItem value="void">Cancelled</SelectItem></SelectContent></Select>
            <Button className="ml-auto" onClick={() => setSelling(true)} data-testid="sell-gift"><Plus className="mr-2 h-4 w-4" />Sell a card</Button>
          </div>
          {list.data && <p className="text-sm text-muted-foreground">Still to be spent on active cards: <b className="text-foreground" data-testid="gift-owed">{rupees(list.data.outstanding_paise)}</b></p>}
          <Card><CardContent className="p-0">
            {list.error instanceof ApiError ? <p className="p-6 text-sm text-destructive">{list.error.message}</p>
              : !list.data ? <Skeleton className="h-40 w-full" />
              : list.data.cards.length === 0 ? <p className="flex items-center gap-2 p-6 text-sm text-muted-foreground"><Gift className="h-4 w-4" />No gift cards yet.</p> : (
                <Table data-testid="gift-table"><TableHeader><TableRow><TableHead>Code</TableHead><TableHead>Buyer</TableHead><TableHead>Ends</TableHead><TableHead className="text-right">Balance</TableHead><TableHead>Status</TableHead></TableRow></TableHeader>
                  <TableBody>{list.data.cards.map((c) => (
                    <TableRow key={c.id} className="cursor-pointer" onClick={() => setOpen(c.id)}>
                      <TableCell className="font-mono">{c.show_code}</TableCell><TableCell>{c.buyer_name || "–"}{c.buyer_phone && <div className="text-xs text-muted-foreground">{c.buyer_phone}</div>}</TableCell>
                      <TableCell>{c.expires_on ? new Date(c.expires_on + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "never"}</TableCell>
                      <TableCell className="text-right">{rupees(c.balance_paise)}<div className="text-xs text-muted-foreground">of {rupees(c.initial_paise)}</div></TableCell>
                      <TableCell><Badge variant={c.state === "active" ? "default" : "secondary"}>{STATE_LABEL[c.state]}</Badge></TableCell></TableRow>))}</TableBody></Table>)}
          </CardContent></Card>
        </>
      )}
      <SellGiftCardDialog open={selling} onClose={() => setSelling(false)} shop={shop} />
      <GiftCardDialog id={open} onClose={() => setOpen(null)} />
    </div>
  );
}
