"use client";
import { useState } from "react";
import { CheckCircle2, KeyRound, RefreshCw, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { useActivate, useDevNotices, useLicence, useReadNotice, useSyncNow } from "../api";

const dateText = (iso: string | null) => (iso ? new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" }) : "–");
const stamp = (s: string | null) => (s ? new Date(s).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "numeric", minute: "2-digit" }) : "never");
const MODE = {
  none: ["No subscription set up", "secondary"], active: ["Active", "default"], grace: ["Ended: extra days", "destructive"], expired: ["Ended", "destructive"],
  suspended: ["Paused", "destructive"], unplanned: ["No plan yet", "secondary"], invalid: ["Could not be checked", "destructive"],
} as const;

/** The shop's subscription: the plan and its end date, the activation key, and the developer's messages. */
export function SubscriptionView() {
  const lic = useLicence().data;
  const notices = useDevNotices().data ?? [];
  const activate = useActivate(), sync = useSyncNow(), read = useReadNotice();
  const [key, setKey] = useState("");
  if (!lic) return <Skeleton className="h-64 w-full max-w-2xl" />;
  const [label, tone] = MODE[lic.mode];
  return (
    <div className="max-w-2xl space-y-4" data-testid="subscription">
      <Card><CardHeader><CardTitle className="flex items-center gap-2 text-base">Your plan <Badge variant={tone} data-testid="licence-mode">{label}</Badge></CardTitle>
        <CardDescription>{lic.activated ? `Activated with key ending ${lic.key_hint}` : lic.configured ? "Type the activation key you were given to start." : "This copy is not set up to check a subscription. Every feature is on."}</CardDescription></CardHeader>
        <CardContent className="space-y-3 text-sm">
          {lic.activated && <>
            <div className="grid gap-2 sm:grid-cols-3">
              <div><p className="text-muted-foreground">Plan</p><p className="font-semibold" data-testid="licence-plan">{lic.plan_name || "–"}</p></div>
              <div><p className="text-muted-foreground">Valid until</p><p className="font-semibold" data-testid="licence-until">{dateText(lic.valid_until)}</p></div>
              <div><p className="text-muted-foreground">Days left</p><p className="font-semibold">{lic.days_left ?? "–"}</p></div>
            </div>
            {lic.features.length > 0 && <div className="flex flex-wrap gap-1.5" data-testid="licence-features">{lic.features.map((f) => <Badge key={f} variant="outline"><CheckCircle2 className="mr-1 h-3 w-3" />{f}</Badge>)}</div>}
            {lic.mode === "grace" && <p className="text-destructive">Paid features stop on {dateText(lic.grace_until)}.</p>}
            <div className="flex flex-wrap items-center gap-3 border-t pt-3">
              <LoadingButton variant="outline" size="sm" isLoading={sync.isPending} onClick={() => sync.mutate()} data-testid="sync-now"><RefreshCw className="mr-2 h-4 w-4" />Check now</LoadingButton>
              <span className="text-xs text-muted-foreground">Last checked {stamp(lic.last_ok_at)}. It also checks by itself when there is internet.</span>
            </div>
            {lic.last_error && <p className="flex items-start gap-1 text-xs text-destructive"><XCircle className="mt-0.5 h-3 w-3 shrink-0" />{lic.last_error}</p>}
          </>}
          {lic.configured && (
            <form className="flex flex-wrap items-end gap-2 border-t pt-3" onSubmit={(e) => { e.preventDefault(); activate.mutate(key, { onSuccess: () => setKey("") }); }}>
              <div className="min-w-48 flex-1 space-y-1.5"><Label htmlFor="akey">{lic.activated ? "Use a different key" : "Activation key"}</Label>
                <Input id="akey" className="font-mono uppercase" placeholder="DSP-XXXX-XXXX-XXXX" value={key} onChange={(e) => setKey(e.target.value)} autoComplete="off" /></div>
              <LoadingButton type="submit" isLoading={activate.isPending} disabled={key.trim().length < 12}><KeyRound className="mr-2 h-4 w-4" />Activate</LoadingButton>
            </form>)}
        </CardContent></Card>
      <Card><CardHeader><CardTitle className="text-base">Messages from Derive</CardTitle></CardHeader>
        <CardContent className="space-y-2" data-testid="dev-notices">
          {notices.length === 0 && <p className="text-sm text-muted-foreground">No messages.</p>}
          {notices.map((n) => (
            <div key={n.id} className="rounded-md border p-3 text-sm"><div className="flex items-start justify-between gap-2"><p className="font-medium">{n.title}{!n.read && <Badge className="ml-2">New</Badge>}</p>
              {!n.read && <Button size="sm" variant="ghost" onClick={() => read.mutate(n.id)}>Mark read</Button>}</div>
              <p className="mt-1 whitespace-pre-wrap text-muted-foreground">{n.body}</p><p className="mt-1 text-xs text-muted-foreground">{stamp(n.created_at)}</p></div>))}
        </CardContent></Card>
    </div>
  );
}
