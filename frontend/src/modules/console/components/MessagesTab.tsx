"use client";
import { useState } from "react";
import { Send } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { type ShopState, useEndNotice, useNotices, usePlans, useSendNotice } from "../api";
import { STATE_LABEL } from "./OverviewTab";

const KINDS = [["info", "Notice"], ["renewal", "Renewal"], ["offer", "Offer"], ["maintenance", "Maintenance"]] as const;
const WHO: Record<string, string> = { all: "All shops", plan: "Shops on a plan", state: "Shops by status" };

/** A message that shows inside the shops' POS: to all, to one plan, or to shops in one status (say, everyone whose plan is ending). */
export function MessagesTab() {
  const plans = usePlans(), notices = useNotices(), send = useSendNotice(), end = useEndNotice();
  const [title, setTitle] = useState(""), [body, setBody] = useState(""), [kind, setKind] = useState("info"), [aud, setAud] = useState("all");
  const [plan, setPlan] = useState(""), [state, setState] = useState<ShopState>("expiring"), [until, setUntil] = useState("");
  function submit(e: React.FormEvent) {
    e.preventDefault();
    send.mutate({ title, body, kind, audience: aud, ...(aud === "plan" ? { plan } : {}), ...(aud === "state" ? { state } : {}), ...(until ? { expires_on: until } : {}) },
      { onSuccess: () => { toast.success("Sent. Shops get it the next time their POS checks in."); setTitle(""); setBody(""); } });
  }
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,26rem)_1fr]" data-testid="console-messages">
      <Card><CardHeader><CardTitle className="text-base">New message</CardTitle><CardDescription>To message one shop, open it in Shops.</CardDescription></CardHeader><CardContent>
        <form onSubmit={submit} className="space-y-3">
          <div className="space-y-1.5"><Label htmlFor="mt">Title</Label><Input id="mt" maxLength={80} value={title} onChange={(e) => setTitle(e.target.value)} /></div>
          <div className="space-y-1.5"><Label htmlFor="mb">Message</Label><Textarea id="mb" rows={4} value={body} onChange={(e) => setBody(e.target.value)} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5"><Label>Kind</Label><Select value={kind} onValueChange={setKind}><SelectTrigger className="w-full" aria-label="Kind"><SelectValue /></SelectTrigger><SelectContent>{KINDS.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent></Select></div>
            <div className="space-y-1.5"><Label>Send to</Label><Select value={aud} onValueChange={setAud}><SelectTrigger className="w-full" aria-label="Send to" data-testid="audience"><SelectValue /></SelectTrigger><SelectContent>{Object.entries(WHO).map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent></Select></div>
          </div>
          {aud === "plan" && <Select value={plan} onValueChange={setPlan}><SelectTrigger className="w-full" aria-label="Plan"><SelectValue placeholder="Choose a plan" /></SelectTrigger><SelectContent>{plans.data?.map((p) => <SelectItem key={p.code} value={p.code}>{p.name}</SelectItem>)}</SelectContent></Select>}
          {aud === "state" && <Select value={state} onValueChange={(v) => setState(v as ShopState)}><SelectTrigger className="w-full" aria-label="Status" data-testid="audience-state"><SelectValue /></SelectTrigger><SelectContent>{(Object.keys(STATE_LABEL) as ShopState[]).map((k) => <SelectItem key={k} value={k}>{STATE_LABEL[k]}</SelectItem>)}</SelectContent></Select>}
          <div className="space-y-1.5"><Label htmlFor="mu">Show until (optional)</Label><Input id="mu" type="date" value={until} onChange={(e) => setUntil(e.target.value)} /></div>
          <LoadingButton type="submit" isLoading={send.isPending} disabled={!title.trim() || !body.trim() || (aud === "plan" && !plan)} data-testid="send-notice"><Send className="mr-2 h-4 w-4" />Send</LoadingButton>
        </form></CardContent></Card>
      <Card><CardHeader><CardTitle className="text-base">Sent</CardTitle></CardHeader><CardContent className="space-y-2" data-testid="notice-list">
        {notices.data?.length === 0 && <p className="text-sm text-muted-foreground">Nothing sent yet.</p>}
        {notices.data?.map((n) => (
          <div key={n.id} className="rounded-md border p-3 text-sm"><div className="flex items-start justify-between gap-2"><p className="font-medium">{n.title} <Badge variant="outline">{n.kind}</Badge>{n.ended && <Badge variant="secondary" className="ml-1">Taken back</Badge>}</p>
            {!n.ended && <Button size="sm" variant="ghost" onClick={() => end.mutate(n.id)}>Take back</Button>}</div>
            <p className="mt-1 whitespace-pre-wrap text-muted-foreground">{n.body}</p>
            <p className="mt-1 text-xs text-muted-foreground">To {n.audience === "all" ? "all shops" : n.audience === "plan" ? `plan ${n.audience_value}` : n.audience === "state" ? `shops: ${STATE_LABEL[n.audience_value as ShopState] ?? n.audience_value}` : "chosen shops"} · {n.targets} shops · delivered {n.delivered} · read {n.read}</p></div>))}
      </CardContent></Card>
    </div>
  );
}
