"use client";
import { useState } from "react";
import { AlertTriangle, Lock, MonitorSmartphone, Plus } from "lucide-react";
import { toast } from "sonner";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { type Counter, getOpenLink, ipBase, isLocked, isStale, linkOptions, mainBase, useCounters, useDeleteCounter, useNewLink, useSaveCounterSettings, useUnpair } from "../api";
import { AddCounterDialog } from "./AddCounterDialog";
import { AddressCard } from "./AddressCard";
import { CounterCard } from "./CounterCard";
import { CounterLinkDialog } from "./CounterLinkDialog";

/** Billing counters: make a link for each phone, tablet or monitor, see who is connected and billing, and decide whether cashiers may sign in anywhere. */
export function CountersView() {
  const q = useCounters();
  const saveSettings = useSaveCounterSettings();
  const newLink = useNewLink();
  const unpair = useUnpair();
  const remove = useDeleteCounter();
  const [adding, setAdding] = useState(false);
  const [shown, setShown] = useState<{ c: Counter; token: string } | null>(null);
  const [ask, setAsk] = useState<{ c: Counter; what: "unpair" | "remove" } | null>(null);

  if (isLocked(q.error)) return <Card className="max-w-xl" data-testid="counters-locked"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Billing counters are not included in your plan. Ask to add them.</p></CardContent></Card>;
  const d = q.data;
  if (!d) return <Skeleton className="h-64 w-full max-w-5xl" />;
  const { settings: s, counters, addresses } = d;
  const full = s.used >= s.limit;
  const base = mainBase(s, addresses);
  const stale = counters.filter((c) => isStale(c, s, addresses));
  const free = [...Array(counters.length + 1).keys()].map((i) => i + 1).find((n) => !counters.some((c) => c.number === n)) ?? counters.length + 1;

  async function makeLink(c: Counter) {
    try { const r = await newLink.mutateAsync({ id: c.id, base }); setShown({ c: r.counter, token: r.token }); } catch { /* shown by the hook */ }
  }

  async function showQr(c: Counter) {
    try { const r = await getOpenLink(c.id); setShown({ c: r.counter, token: r.token }); } catch { toast.error("That link is no longer open. Press New link."); }
  }

  return (
    <div className="max-w-5xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground" data-testid="counter-usage"><MonitorSmartphone className="mr-1 inline h-4 w-4" />{s.used} of {s.limit} counters in use on your plan</p>
        <Button onClick={() => setAdding(true)} disabled={full} data-testid="add-counter"><Plus className="mr-1 h-4 w-4" />New counter</Button>
      </div>
      {full && <p className="-mt-3 text-xs text-muted-foreground">Your plan&apos;s counters are all in use. Switch one off, remove one, or upgrade the plan.</p>}

      {stale.length > 0 && (
        <div className="flex items-start gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm" data-testid="stale-banner"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <p>This computer&apos;s network address has changed. The link{stale.length > 1 ? "s" : ""} for {stale.map((c) => c.name).join(", ")} {stale.length > 1 ? "were" : "was"} made with the old address and will not open. Press <b>New link</b> on {stale.length > 1 ? "each" : "it"}{!s.use_name && ", or switch on “Use a name” below so this does not happen again"}.</p></div>)}

      {counters.length === 0 ? (
        <Card><CardContent className="p-6 text-sm text-muted-foreground" data-testid="counters-empty">No counters yet. Add one, open its link on a phone, tablet or monitor, and the cashier can start billing from there.</CardContent></Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" data-testid="counter-list">
          {counters.map((c) => <CounterCard key={c.id} c={c} stale={isStale(c, s, addresses)} onLink={() => void makeLink(c)} onShow={() => void showQr(c)} onUnpair={() => setAsk({ c, what: "unpair" })} onDelete={() => setAsk({ c, what: "remove" })} />)}
        </div>)}

      <Card>
        <CardHeader><CardTitle className="text-base">Rules</CardTitle><CardDescription>Cashiers keep their own email and password. Reset them in Manage People.</CardDescription></CardHeader>
        <CardContent className="space-y-4">
          <label className="flex items-start gap-3 text-sm"><Switch checked={s.require_link} onCheckedChange={(v) => saveSettings.mutate({ require_link: v }, { onSuccess: () => toast.success(v ? "Cashiers can sign in only on connected counters" : "Cashiers can sign in anywhere") })} data-testid="require-link" />
            <span>Cashiers can sign in only on a connected counter<span className="block text-xs text-muted-foreground">Safer: a cashier who knows the address cannot bill from a personal phone. You and your managers can always sign in.</span></span></label>
        </CardContent>
      </Card>
      <AddressCard s={s} addresses={addresses} />

      <AddCounterDialog base={base} open={adding} onClose={() => setAdding(false)} next={free} onMade={(c, token) => setShown({ c, token })} />
      <CounterLinkDialog address={ipBase(s, addresses)} open={!!shown} onClose={() => setShown(null)} name={shown?.c.name ?? ""} daily={shown?.c.daily ?? false} link={shown ? linkOptions(shown.token, s, addresses).link : ""} alt={shown ? linkOptions(shown.token, s, addresses).alt : ""} />
      <AlertDialog open={!!ask} onOpenChange={(o) => !o && setAsk(null)}>
        <AlertDialogContent data-testid="counter-confirm">
          <AlertDialogHeader><AlertDialogTitle>{ask?.what === "remove" ? `Remove ${ask.c.name}?` : `Disconnect ${ask?.c.name}?`}</AlertDialogTitle>
            <AlertDialogDescription>{ask?.what === "remove" ? "The counter and its link are deleted and its device is disconnected. Past bills are not touched." : "The device is disconnected and its link stops working. Make a new link to connect a device again."}</AlertDialogDescription></AlertDialogHeader>
          <AlertDialogFooter><AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction onClick={async () => { if (!ask) return; try { await (ask.what === "remove" ? remove : unpair).mutateAsync(ask.c.id); } catch { return; } setAsk(null); }}>{ask?.what === "remove" ? "Remove" : "Disconnect"}</AlertDialogAction></AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
