"use client";
import { useState } from "react";
import { MessageCircle, Send } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type Channel, useSendable, useSendInvoice } from "../api";

/** On a bill: send it to the customer on WhatsApp or Telegram. Shows nothing unless the plan includes messaging and a channel is connected. */
export function SendBillButton({ invoiceId, phone }: { invoiceId: string; phone: string }) {
  const s = useSendable();
  const send = useSendInvoice();
  const [to, setTo] = useState(phone);
  if (!s.data?.enabled || (!s.data.whatsapp && !s.data.telegram)) return null;
  async function go(channel: Channel) {
    try { await send.mutateAsync({ invoice_id: invoiceId, channel, to }); toast.success(`Bill sent on ${channel === "whatsapp" ? "WhatsApp" : "Telegram"}.`); } catch { /* shown by the hook */ }
  }
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border p-2" data-testid="send-bill">
      <Input value={to} onChange={(e) => setTo(e.target.value)} placeholder="Customer's number" className="h-8 w-44" aria-label="Customer's number" data-testid="send-bill-to" />
      {s.data.whatsapp && <Button size="sm" variant="outline" disabled={send.isPending} onClick={() => void go("whatsapp")} data-testid="send-wa"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</Button>}
      {s.data.telegram && <Button size="sm" variant="outline" disabled={send.isPending} onClick={() => void go("telegram")} data-testid="send-tg"><Send className="mr-1 h-4 w-4" />Telegram</Button>}
    </div>
  );
}
