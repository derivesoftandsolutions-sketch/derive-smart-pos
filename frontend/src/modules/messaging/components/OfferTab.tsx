"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Textarea } from "@/components/ui/textarea";
import { type Channel, type Overview, useSendOffer } from "../api";

/** One message to everyone who agreed. The shop is told how many it reached. */
export function OfferTab({ o }: { o: Overview }) {
  const send = useSendOffer();
  const [text, setText] = useState("");
  const [on, setOn] = useState<Record<Channel, boolean>>({ whatsapp: true, telegram: true });
  const ready = (c: Channel) => o[c].state === "connected";
  const chosen = (["whatsapp", "telegram"] as Channel[]).filter((c) => on[c] && ready(c));
  async function go() {
    try {
      const r = await send.mutateAsync({ text, channels: chosen });
      toast[r.failed ? "warning" : "success"](`Sent to ${r.sent} customer${r.sent === 1 ? "" : "s"}${r.failed ? `, ${r.failed} could not be reached (see Help → recent messages)` : ""}.`);
      if (!r.failed) setText("");
    } catch { /* shown by the hook */ }
  }
  return (
    <Card className="max-w-2xl" data-testid="offer-tab">
      <CardHeader><CardTitle className="text-base">Send an offer or discount</CardTitle><CardDescription>Goes only to customers who agreed (Customers tab). Keep it short and clear, and say how to claim the offer.</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1.5"><Label htmlFor="offer-text">Message</Label>
          <Textarea id="offer-text" rows={5} maxLength={1000} value={text} onChange={(e) => setText(e.target.value)} placeholder="10% off on all oils this week at Root & Seed. Show this message at the counter." data-testid="offer-text" />
          <p className="text-right text-xs text-muted-foreground">{text.length} / 1000</p></div>
        <div className="flex flex-wrap gap-6">
          {(["whatsapp", "telegram"] as Channel[]).map((c) => (
            <label key={c} className="flex items-center gap-2 text-sm"><Checkbox checked={on[c] && ready(c)} disabled={!ready(c)} onCheckedChange={(x) => setOn((s) => ({ ...s, [c]: x === true }))} />
              {c === "whatsapp" ? "WhatsApp" : "Telegram"}{!ready(c) && <span className="text-xs text-muted-foreground">(not connected)</span>}</label>))}
        </div>
        <LoadingButton isLoading={send.isPending} loadingText="Sending…" disabled={!text.trim() || chosen.length === 0} onClick={() => void go()} data-testid="send-offer">Send to customers who agreed</LoadingButton>
      </CardContent>
    </Card>
  );
}
