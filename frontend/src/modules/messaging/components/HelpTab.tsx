"use client";
import { useState } from "react";
import { CheckCircle2, LifeBuoy, Mail, MessageCircle, Phone } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Textarea } from "@/components/ui/textarea";
import { type Contact, FieldError, useLog, useSendTicket, useTickets } from "../api";

function Contacts({ c }: { c: Contact }) {
  return (
    <div className="flex flex-wrap gap-4 text-sm" data-testid="contact-options">
      {c.whatsapp_link && <a className="flex items-center gap-1 underline" href={c.whatsapp_link} target="_blank" rel="noreferrer"><MessageCircle className="h-4 w-4" />WhatsApp us</a>}
      {c.phone && <a className="flex items-center gap-1 underline" href={`tel:${c.phone.replace(/\s/g, "")}`}><Phone className="h-4 w-4" />{c.phone}</a>}
      {c.email && <a className="flex items-center gap-1 underline" href={`mailto:${c.email}`}><Mail className="h-4 w-4" />{c.email}</a>}
    </div>);
}

/** Ask us for help, or ask us to set up the Meta app for you (a paid service). A help request can carry the recent errors, never a token. */
export function HelpTab({ contact, defaultKind = "help" }: { contact: Contact; defaultKind?: "help" | "setup" }) {
  const send = useSendTicket();
  const log = useLog();
  const tickets = useTickets();
  const [kind, setKind] = useState<"help" | "setup">(defaultKind);
  const [v, setV] = useState({ contact_name: "", contact_phone: "", contact_email: "", notes: "" });
  const [diag, setDiag] = useState(true);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const set = (k: keyof typeof v, x: string) => setV((o) => ({ ...o, [k]: x }));
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErrors({}); setDone(false);
    try { await send.mutateAsync({ kind, ...v, include_diagnostics: kind === "help" && diag }); setDone(true); setV({ contact_name: "", contact_phone: "", contact_email: "", notes: "" }); toast.success("Sent. We will contact you."); }
    catch (err) { if (err instanceof FieldError) { setErrors(err.fields); toast.error(err.message); } }
  }
  const box = (k: keyof typeof v, label: string, area = false) => (
    <div className="space-y-1.5"><Label htmlFor={`h-${k}`}>{label}</Label>
      {area ? <Textarea id={`h-${k}`} rows={3} maxLength={1000} value={v[k]} onChange={(e) => set(k, e.target.value)} data-testid={`h-${k}`} />
        : <Input id={`h-${k}`} value={v[k]} onChange={(e) => set(k, e.target.value)} aria-invalid={!!errors[k]} data-testid={`h-${k}`} />}
      {errors[k] && <p className="text-xs text-destructive">{errors[k]}</p>}</div>);
  const rows = log.data?.log ?? [];
  return (
    <div className="grid max-w-5xl gap-6 lg:grid-cols-2" data-testid="help-tab">
      <Card>
        <CardHeader><CardTitle className="flex items-center gap-2 text-base"><LifeBuoy className="h-5 w-5" />Contact us</CardTitle>
          <CardDescription>Stuck, or want us to set up the Meta app for you?</CardDescription></CardHeader>
        <CardContent className="space-y-4">
          <Contacts c={contact} />
          <div className="flex gap-2 text-sm">
            {(["help", "setup"] as const).map((k) => <button key={k} type="button" onClick={() => setKind(k)} data-testid={`kind-${k}`}
              className={`rounded-full border px-3 py-1 ${kind === k ? "border-primary bg-primary/10 font-medium" : "text-muted-foreground"}`}>{k === "help" ? "I have a problem" : "Set it up for me (paid)"}</button>)}
          </div>
          {kind === "setup" && <p className="rounded-md bg-muted/60 p-3 text-sm">We create the Meta app and WhatsApp account with you and fill in the values. This is a paid one-time service. Meta&apos;s own message charges always go to your account, never through us.</p>}
          <form onSubmit={submit} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">{box("contact_name", "Your name")}{box("contact_phone", "Phone")}</div>
            {box("contact_email", "Email (optional)")}
            {box("notes", kind === "help" ? "What is going wrong?" : "Anything we should know?", true)}
            {kind === "help" && <label className="flex items-start gap-2 text-sm"><Checkbox checked={diag} onCheckedChange={(c) => setDiag(c === true)} className="mt-0.5" />
              <span>Send the recent errors so you do not have to explain them. Never your token, your messages or customers&apos; full numbers.</span></label>}
            <LoadingButton type="submit" isLoading={send.isPending} loadingText="Sending…" data-testid="send-ticket">{kind === "help" ? "Send to support" : "Request setup"}</LoadingButton>
            {done && <p className="flex items-center gap-1 text-sm text-emerald-700 dark:text-emerald-400" data-testid="ticket-sent"><CheckCircle2 className="h-4 w-4" />We have your request.</p>}
          </form>
          {(tickets.data?.tickets.length ?? 0) > 0 && <p className="text-xs text-muted-foreground">Your earlier requests: {tickets.data!.tickets.length}. Latest: {tickets.data!.tickets[0].kind === "setup" ? "setup" : "help"} · {tickets.data!.tickets[0].status}.</p>}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle className="text-base">Recent messages</CardTitle><CardDescription>What was sent and what went wrong. The text of messages is never kept.</CardDescription></CardHeader>
        <CardContent className="space-y-2" data-testid="log">
          {rows.length === 0 ? <p className="text-sm text-muted-foreground">Nothing sent yet.</p> : rows.slice(0, 12).map((r, n) => (
            <div key={n} className="rounded-md border p-2 text-sm"><div className="flex justify-between gap-2"><span>{r.channel} · {r.kind} · {r.to || "—"}</span><span className={r.ok ? "text-emerald-600" : "text-destructive"}>{r.ok ? "sent" : "failed"}</span></div>
              {!r.ok && <p className="mt-1 text-xs text-muted-foreground">{r.error}{r.advice && ` — ${r.advice}`}</p>}</div>))}
        </CardContent>
      </Card>
    </div>
  );
}
