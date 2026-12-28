"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { type ChannelInfo, FieldError, useSaveChannel } from "../api";

const FIELDS: { id: string; label: string; hint: string; secret?: boolean }[] = [
  { id: "token", label: "Access token", hint: "Meta Business Settings → System users → Generate token (permanent).", secret: true },
  { id: "phone_id", label: "Phone number ID", hint: "Meta app → WhatsApp → API Setup." },
  { id: "waba_id", label: "WhatsApp Business Account ID", hint: "Same screen, under the phone number." },
  { id: "owner_to", label: "Your own WhatsApp number", hint: "The setup test message is sent here. With country code (9198…)." },
];

/** The shop pastes its own Meta values. They are checked with Meta, a test message goes to the owner, then they are saved encrypted. */
export function WhatsAppForm({ info, onDone }: { info: ChannelInfo; onDone: () => void }) {
  const save = useSaveChannel("whatsapp");
  const c = info.config ?? {};
  const [v, setV] = useState<Record<string, string>>({ token: "", phone_id: c.phone_id ?? "", waba_id: c.waba_id ?? "", owner_to: c.owner_to ?? "", tpl_invoice: c.tpl_invoice ?? "", tpl_offer: c.tpl_offer ?? "", tpl_reminder: c.tpl_reminder ?? "", tpl_lang: c.tpl_lang ?? "en" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const set = (k: string, x: string) => setV((o) => ({ ...o, [k]: x }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErrors({});
    try {
      const r = await save.mutateAsync(v);
      if (r.state === "connected") { toast.success("Setup success. A test message was sent to your WhatsApp."); onDone(); }
      else toast.error(r.problem || "Saved, but the check failed.");
    } catch (err) {
      if (err instanceof FieldError) { setErrors(err.fields); toast.error(err.message); } else toast.error("Could not save.");
    }
  }
  const field = (id: string, label: string, hint: string, secret = false) => (
    <div className="space-y-1.5" key={id}>
      <Label htmlFor={`wa-${id}`}>{label}</Label>
      <Input id={`wa-${id}`} data-testid={`wa-${id}`} value={v[id]} type={secret ? "password" : "text"} autoComplete="off" spellCheck={false}
        placeholder={secret && info.token_hint ? `Saved (${info.token_hint}). Leave empty to keep it.` : ""} onChange={(e) => set(id, e.target.value)} aria-invalid={!!errors[id]} />
      <p className={errors[id] ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>{errors[id] || hint}</p>
    </div>);
  return (
    <form onSubmit={submit} className="space-y-4" data-testid="wa-form">
      <div className="grid gap-4 sm:grid-cols-2">{FIELDS.map((f) => field(f.id, f.label, f.hint, f.secret))}</div>
      <details className="rounded-lg border p-3 text-sm">
        <summary className="cursor-pointer font-medium">Message templates (optional, needed to message people who have not written to you today)</summary>
        <div className="mt-3 grid gap-4 sm:grid-cols-2">
          {field("tpl_invoice", "Bill template", "Approved Utility template with one variable {{1}}.")}
          {field("tpl_offer", "Offer template", "Approved Marketing template with one variable {{1}}.")}
          {field("tpl_reminder", "Reminder template", "For money owed. Utility template with {{1}}. Empty = the bill template.")}
          {field("tpl_lang", "Template language", "For example en or en_US.")}
        </div>
      </details>
      <LoadingButton type="submit" isLoading={save.isPending} loadingText="Checking with Meta…" data-testid="wa-save">Save and send a test message</LoadingButton>
    </form>
  );
}
