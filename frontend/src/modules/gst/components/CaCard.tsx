"use client";
import { useEffect, useState } from "react";
import { Download, Mail, MessageCircle, Send } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { caZipUrl, useCaConfig, useCaStatus, useMarkSentToCa, useSaveCaConfig, useSendToCa } from "../api";

export const dueText = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
const DAYS = Array.from({ length: 28 }, (_, i) => i + 1);

/** Bills of the last finished month (or quarter) zipped and sent to the CA by a chosen day, with a reminder on the dashboard two days before. */
export function CaCard() {
  const { data: cfg } = useCaConfig();
  const status = useCaStatus();
  const save = useSaveCaConfig();
  const send = useSendToCa();
  const mark = useMarkSentToCa();
  const [v, setV] = useState({ name: "", email: "", phone: "" });
  useEffect(() => { if (cfg) setV({ name: cfg.name, email: cfg.email, phone: cfg.phone }); }, [cfg]);
  if (!cfg) return <Skeleton className="mb-4 h-48 w-full" />;
  const s = status.data;
  const set = (k: keyof typeof v, x: string) => setV((c) => ({ ...c, [k]: x }));
  async function saveContact(e: React.FormEvent) {
    e.preventDefault();
    try { await save.mutateAsync(v); } catch { return; }
    toast.success("Saved");
  }
  return (
    <Card className="mb-4" data-testid="ca-card">
      <CardHeader><CardTitle className="text-base">Send bills to your CA</CardTitle>
        <CardDescription>Every bill and credit note of the last finished month (or quarter) as PDF files in one zip, with the GST tables as CSV. You are reminded on the dashboard {s?.remind_days ?? 2} days before the day you choose.</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-center justify-between gap-3 rounded-md border p-3">
          <div><Label htmlFor="caon">Remind me to send the bills</Label><p className="text-xs text-muted-foreground">Off by default. Add your CA's email or WhatsApp number first.</p></div>
          <Switch id="caon" checked={cfg.on} disabled={save.isPending} onCheckedChange={(on) => save.mutate({ on })} />
        </div>
        <form onSubmit={saveContact} className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-2"><Label htmlFor="caname">CA's name</Label><Input id="caname" maxLength={80} value={v.name} onChange={(e) => set("name", e.target.value)} /></div>
          <div className="space-y-2"><Label htmlFor="caemail">CA's email</Label><Input id="caemail" type="email" maxLength={120} value={v.email} onChange={(e) => set("email", e.target.value)} placeholder="ca@example.com" /></div>
          <div className="space-y-2"><Label htmlFor="caphone">CA's WhatsApp number</Label><Input id="caphone" inputMode="tel" value={v.phone} onChange={(e) => set("phone", e.target.value)} placeholder="10 digits" /></div>
          <div className="sm:col-span-3"><LoadingButton type="submit" variant="outline" isLoading={save.isPending}>Save CA details</LoadingButton></div>
        </form>
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-2"><Label>Send by this day of every month</Label>
            <Select value={String(cfg.day)} onValueChange={(d) => save.mutate({ day: Number(d) })}>
              <SelectTrigger className="w-full" data-testid="ca-day"><SelectValue /></SelectTrigger>
              <SelectContent>{DAYS.map((d) => <SelectItem key={d} value={String(d)}>{d}</SelectItem>)}</SelectContent>
            </Select>
            <p className="text-xs text-muted-foreground">The bills of the month before are due on this day.</p></div>
          <div className="flex items-start justify-between gap-3 rounded-md border p-3">
            <div><Label htmlFor="caauto">Email it by itself</Label><p className="text-xs text-muted-foreground">On the day, when someone opens the app. Needs the CA's email.</p></div>
            <Switch id="caauto" checked={cfg.auto} disabled={save.isPending} onCheckedChange={(auto) => save.mutate({ auto })} />
          </div>
          <div className="flex items-start justify-between gap-3 rounded-md border p-3">
            <div><Label htmlFor="cacopy">Copy to my email</Label><p className="text-xs text-muted-foreground">The email address in Store Settings gets a copy.</p></div>
            <Switch id="cacopy" checked={cfg.copy_me} disabled={save.isPending} onCheckedChange={(copy_me) => save.mutate({ copy_me })} />
          </div>
        </div>
        {s && (
          <div className="space-y-3 rounded-md bg-muted/50 p-3" data-testid="ca-status">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span>Bills of <b>{s.period.label}</b>{cfg.on && <> are due on <b>{dueText(s.due)}</b></>}</span>
              {s.state === "sent" && <Badge data-testid="ca-state">Sent {new Date(s.sent_at).toLocaleDateString("en-IN")}</Badge>}
              {s.state === "overdue" && <Badge variant="destructive" data-testid="ca-state">Overdue</Badge>}
              {(s.state === "soon" || s.state === "due") && <Badge variant="secondary" data-testid="ca-state">{s.state === "due" ? "Due today" : `Due in ${s.days_left} days`}</Badge>}
            </div>
            {s.error && <p className="text-sm text-destructive" data-testid="ca-error">{s.error}</p>}
            {!cfg.email_ready && <p className="text-xs text-muted-foreground">Email is not set up on this computer (EMAIL_HOST_USER and EMAIL_HOST_PASSWORD). You can still download the zip.</p>}
            <div className="flex flex-wrap gap-2">
              <LoadingButton size="sm" isLoading={send.isPending} disabled={!s.has_email || !cfg.email_ready} onClick={() => send.mutate()} data-testid="ca-send"><Mail className="mr-2 h-4 w-4" />Email to CA now</LoadingButton>
              <Button size="sm" variant="outline" asChild><a href={caZipUrl()} download data-testid="ca-zip"><Download className="mr-2 h-4 w-4" />Download zip</a></Button>
              {s.wa_url && <Button size="sm" variant="outline" asChild><a href={s.wa_url} target="_blank" rel="noreferrer" data-testid="ca-wa"><MessageCircle className="mr-2 h-4 w-4" />WhatsApp the CA</a></Button>}
              {s.state !== "sent" && <LoadingButton size="sm" variant="ghost" isLoading={mark.isPending} onClick={() => mark.mutate()} data-testid="ca-mark"><Send className="mr-2 h-4 w-4" />I sent it myself</LoadingButton>}
            </div>
            {s.wa_url && <p className="text-xs text-muted-foreground">WhatsApp cannot take files from here: download the zip, then attach it in the chat that opens.</p>}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
