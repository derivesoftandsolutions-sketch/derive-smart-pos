"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { type Channel, type Overview, useDues, useSendReminders } from "../api";

const rupees = (p: number) => `₹${(p / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Customers who owe money (udhaar). Tick some or send to everyone who owes. Nobody gets two reminders in one day. */
export function DuesTab({ o }: { o: Overview }) {
  const q = useDues(true);
  const send = useSendReminders();
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const ready = (c: Channel) => o[c].state === "connected";
  const toggle = (p: string) => setPicked((s) => { const n = new Set(s); if (n.has(p)) n.delete(p); else n.add(p); return n; });
  async function go(channel: Channel) {
    try {
      const r = await send.mutateAsync({ channels: [channel], phones: picked.size ? [...picked] : undefined });
      const extra = [r.skipped_recent && `${r.skipped_recent} reminded today already`, r.skipped_unreachable && `${r.skipped_unreachable} not reachable on ${channel === "telegram" ? "Telegram" : "WhatsApp"}`, r.failed && `${r.failed} failed (see Help)`].filter(Boolean).join(", ");
      toast[r.failed ? "warning" : "success"](`Reminded ${r.sent} customer${r.sent === 1 ? "" : "s"}${extra ? `. ${extra}` : ""}.`);
      setPicked(new Set());
    } catch { /* shown by the hook */ }
  }
  const rows = q.data?.dues ?? [];
  const total = rows.reduce((a, r) => a + r.due_paise, 0);
  return (
    <Card className="max-w-4xl" data-testid="dues-tab">
      <CardHeader><CardTitle className="text-base">Money owed (udhaar)</CardTitle>
        <CardDescription>A polite reminder with the amount due goes to the customer&apos;s number. Tick customers to send to some, or send to everyone who owes. Nobody is reminded twice in one day.</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        {!q.data ? <Skeleton className="h-32 w-full" /> : rows.length === 0 ? <p className="text-sm text-muted-foreground" data-testid="dues-empty">Nobody with a phone number owes money right now.</p> : (<>
          <p className="text-sm">{rows.length} customer{rows.length === 1 ? "" : "s"} {rows.length === 1 ? "owes" : "owe"} <b data-testid="dues-total">{rupees(total)}</b> in all.</p>
          <Table><TableHeader><TableRow><TableHead className="w-10" /><TableHead>Customer</TableHead><TableHead>Number</TableHead><TableHead className="text-right">Owes</TableHead><TableHead>Last reminder</TableHead></TableRow></TableHeader>
            <TableBody>{rows.map((r) => (
              <TableRow key={r.phone} data-testid="due-row">
                <TableCell><Checkbox checked={picked.has(r.phone)} onCheckedChange={() => toggle(r.phone)} aria-label={`Select ${r.name || r.phone}`} /></TableCell>
                <TableCell>{r.name || "—"}{r.telegram && <span className="ml-2 text-xs text-muted-foreground">Telegram linked</span>}</TableCell>
                <TableCell className="font-mono text-xs">{r.phone}</TableCell><TableCell className="text-right font-medium">{rupees(r.due_paise)}</TableCell>
                <TableCell className="text-xs text-muted-foreground">{r.reminded_at ? `Today ${new Date(r.reminded_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : "—"}</TableCell>
              </TableRow>))}</TableBody></Table>
          <div className="flex flex-wrap gap-2">
            <LoadingButton isLoading={send.isPending} loadingText="Sending…" disabled={!ready("whatsapp")} onClick={() => void go("whatsapp")} data-testid="remind-wa">{picked.size ? `WhatsApp ${picked.size} selected` : "WhatsApp everyone who owes"}</LoadingButton>
            <LoadingButton variant="outline" isLoading={send.isPending} loadingText="Sending…" disabled={!ready("telegram")} onClick={() => void go("telegram")} data-testid="remind-tg">{picked.size ? `Telegram ${picked.size} selected` : "Telegram everyone linked"}</LoadingButton>
          </div>
          {!ready("whatsapp") && !ready("telegram") && <p className="text-xs text-muted-foreground">Connect WhatsApp or Telegram first (Connect tab).</p>}
        </>)}
      </CardContent>
    </Card>
  );
}
