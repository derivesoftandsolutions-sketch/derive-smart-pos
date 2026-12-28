"use client";
import { useEffect, useState } from "react";
import { Lock, Plus } from "lucide-react";
import { toast } from "sonner";
import { rupees } from "@/lib/utils";
import { PageHeader } from "@/components/shared/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { LoyaltySettingsCard } from "@/modules/loyalty/components/LoyaltySettingsCard";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { type Coupon, type Offer, isLocked, useCoupons, useOfferSettings, useOffers, useSaveLimit, useSaveOffer } from "../api";
import { CouponFormDialog } from "./CouponFormDialog";
import { GiftsTab } from "./GiftsTab";
import { OfferFormDialog } from "./OfferFormDialog";

const TONE: Record<string, "default" | "secondary" | "destructive" | "outline"> = { running: "default", scheduled: "outline", expired: "secondary", off: "secondary", "used up": "secondary" };
const dates = (a: string | null, b: string | null) => (a || b ? `${a ?? "any time"} to ${b ?? "no end"}` : "Always");
const what = (o: Offer) => (o.kind === "percent" ? `${o.percent_bp / 100}% off` : o.kind === "amount" ? `${rupees(o.amount_paise)} off each` : `Buy ${o.buy_qty} get ${o.free_qty} free`);
const scopeText = (o: Offer) => (o.scope === "all" ? "Everything" : `${o.scope_ids.length} ${o.scope === "category" ? "categor" + (o.scope_ids.length === 1 ? "y" : "ies") : "product" + (o.scope_ids.length === 1 ? "" : "s")}`);

function OfferSwitch({ offer }: { offer: Offer }) {
  const save = useSaveOffer(offer.id);
  return <Switch checked={offer.is_active} aria-label={`Switch ${offer.name} on or off`} disabled={save.isPending} onCheckedChange={(v) => save.mutate({ is_active: v })} />;
}

function Offers() {
  const list = useOffers();
  const [edit, setEdit] = useState<Offer | undefined>();
  const [open, setOpen] = useState(false);
  return (
    <>
      <div className="mb-4 flex justify-end"><Button onClick={() => { setEdit(undefined); setOpen(true); }} data-testid="add-offer"><Plus className="mr-1 h-4 w-4" />New offer</Button></div>
      <Card><CardContent className="p-0">
        {!list.data ? <Skeleton className="h-40 w-full" /> : list.data.length === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="offers-empty">No offers yet. Make one and it applies at billing by itself.</p> : (
          <Table data-testid="offer-table">
            <TableHeader><TableRow><TableHead>Offer</TableHead><TableHead>Gives</TableHead><TableHead>For</TableHead><TableHead>When</TableHead><TableHead>Status</TableHead><TableHead className="text-right">On</TableHead></TableRow></TableHeader>
            <TableBody>{list.data.map((o) => (
              <TableRow key={o.id} data-testid="offer-row">
                <TableCell className="cursor-pointer font-medium" onClick={() => { setEdit(o); setOpen(true); }}>{o.name}</TableCell>
                <TableCell>{what(o)}</TableCell><TableCell>{scopeText(o)}</TableCell><TableCell className="whitespace-normal text-xs">{dates(o.starts_on, o.ends_on)}</TableCell>
                <TableCell><Badge variant={TONE[o.status]}>{o.status}</Badge></TableCell>
                <TableCell className="text-right"><OfferSwitch offer={o} /></TableCell>
              </TableRow>))}</TableBody>
          </Table>)}
      </CardContent></Card>
      <OfferFormDialog open={open} onClose={() => setOpen(false)} offer={edit} />
    </>
  );
}

function Coupons() {
  const list = useCoupons();
  const [edit, setEdit] = useState<Coupon | undefined>();
  const [open, setOpen] = useState(false);
  return (
    <>
      <div className="mb-4 flex justify-end"><Button onClick={() => { setEdit(undefined); setOpen(true); }} data-testid="add-coupon"><Plus className="mr-1 h-4 w-4" />New coupon</Button></div>
      <Card><CardContent className="p-0">
        {!list.data ? <Skeleton className="h-40 w-full" /> : list.data.length === 0 ? <p className="p-6 text-sm text-muted-foreground" data-testid="coupons-empty">No coupons yet.</p> : (
          <Table data-testid="coupon-table">
            <TableHeader><TableRow><TableHead>Code</TableHead><TableHead>Gives</TableHead><TableHead>Rules</TableHead><TableHead className="text-right">Used</TableHead><TableHead>Status</TableHead></TableRow></TableHeader>
            <TableBody>{list.data.map((c) => (
              <TableRow key={c.id} className="cursor-pointer" onClick={() => { setEdit(c); setOpen(true); }} data-testid="coupon-row">
                <TableCell className="font-mono font-medium">{c.code}{c.auto && <Badge variant="outline" className="ml-2 font-sans">automatic</Badge>}</TableCell>
                <TableCell>{c.kind === "percent" ? `${c.percent_bp / 100}% off` : `${rupees(c.amount_paise)} off`}</TableCell>
                <TableCell className="whitespace-normal text-xs">{[c.min_bill_paise ? `bill from ${rupees(c.min_bill_paise)}` : "", c.max_discount_paise ? `up to ${rupees(c.max_discount_paise)}` : "", dates(c.starts_on, c.ends_on)].filter(Boolean).join(" · ")}</TableCell>
                <TableCell className="text-right">{c.used}{c.usage_limit ? ` / ${c.usage_limit}` : ""}</TableCell>
                <TableCell><Badge variant={TONE[c.status]}>{c.status}</Badge></TableCell>
              </TableRow>))}</TableBody>
          </Table>)}
      </CardContent></Card>
      <CouponFormDialog open={open} onClose={() => setOpen(false)} coupon={edit} />
    </>
  );
}

function Limit() {
  const s = useOfferSettings();
  const save = useSaveLimit();
  const [text, setText] = useState("");
  useEffect(() => { if (s.data) setText(s.data.cashier_max_bp ? s.data.cashier_max_percent : ""); }, [s.data]);
  return (
    <Card className="max-w-xl"><CardHeader><CardTitle className="text-base">Cashier discount limit</CardTitle><CardDescription>How much of a bill a cashier may take off by typing a discount. Managers and the owner have no limit. Empty means cashiers cannot give a typed discount.</CardDescription></CardHeader>
      <CardContent><form className="flex items-end gap-3" onSubmit={async (e) => { e.preventDefault(); try { await save.mutateAsync(text.trim()); } catch { return; } toast.success("Limit saved"); }}>
        <div className="space-y-2"><label htmlFor="climitp" className="text-sm font-medium">Largest discount, percent of the bill</label><Input id="climitp" inputMode="decimal" className="w-40" value={text} onChange={(e) => setText(e.target.value)} placeholder="no discount" /></div>
        <LoadingButton isLoading={save.isPending} loadingText="Saving...">Save limit</LoadingButton></form></CardContent></Card>
  );
}

/** Offers (automatic), coupon codes, and the cashier's own discount limit. */
export function OffersView() {
  const probe = useOffers();
  if (isLocked(probe.error)) return (
    <>
      <PageHeader title="Offers" description="Discounts that apply at billing." />
      <Card className="max-w-xl" data-testid="offers-locked"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Offers and coupons are not included in your plan. Ask to add them.</p></CardContent></Card>
    </>
  );
  return (
    <>
      <PageHeader title="Offers" description="Automatic offers, coupon codes, free gifts and the discount a cashier may give." />
      <Tabs defaultValue="offers">
        <TabsList className="mb-4"><TabsTrigger value="offers">Offers</TabsTrigger><TabsTrigger value="coupons">Coupons</TabsTrigger><TabsTrigger value="gifts">Gifts</TabsTrigger><TabsTrigger value="loyalty">Loyalty</TabsTrigger><TabsTrigger value="limit">Cashier limit</TabsTrigger></TabsList>
        <TabsContent value="offers"><Offers /></TabsContent>
        <TabsContent value="coupons"><Coupons /></TabsContent>
        <TabsContent value="gifts"><GiftsTab /></TabsContent>
        <TabsContent value="loyalty"><LoyaltySettingsCard /></TabsContent>
        <TabsContent value="limit"><Limit /></TabsContent>
      </Tabs>
    </>
  );
}
