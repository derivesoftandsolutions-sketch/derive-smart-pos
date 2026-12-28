"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { type Person, makeLinkCode, pollTelegram, useContacts, useSetOptin } from "../api";

/** Who agreed to get offers. WhatsApp: the shop records the customer's agreement (a tick). Telegram: the customer links their own chat with a code. */
export function ContactsTab({ telegramReady }: { telegramReady: boolean }) {
  const [q, setQ] = useState("");
  const list = useContacts(q);
  const opt = useSetOptin();
  const [code, setCode] = useState<{ person: Person; code: string; bot: string } | null>(null);

  async function link(p: Person) {
    try {
      const r = await makeLinkCode(p.phone, p.name);
      setCode({ person: p, code: r.code, bot: r.bot });
      const t = setInterval(() => void pollTelegram().then((x) => { if (x.linked) { clearInterval(t); setCode(null); toast.success(`${p.name || p.phone} is linked on Telegram.`); void list.refetch(); } }).catch(() => undefined), 4000);
      setTimeout(() => clearInterval(t), 10 * 60 * 1000);
    } catch { toast.error("Could not make a code."); }
  }
  return (
    <div className="space-y-4" data-testid="contacts-tab">
      <p className="text-sm text-muted-foreground">Offers and discounts go only to customers on this list who agreed. Tick WhatsApp only when the customer has said yes. A customer can send STOP on Telegram any time.</p>
      <Input placeholder="Search by name or number" value={q} onChange={(e) => setQ(e.target.value)} className="max-w-sm" aria-label="Search customers" />
      {!list.data ? <Skeleton className="h-40 w-full" /> : list.data.contacts.length === 0 ? <p className="text-sm text-muted-foreground" data-testid="contacts-empty">No customers with a phone number yet. Add customers in Customers.</p> : (
        <Table><TableHeader><TableRow><TableHead>Customer</TableHead><TableHead>Number</TableHead><TableHead className="text-center">WhatsApp offers</TableHead><TableHead>Telegram</TableHead></TableRow></TableHeader>
          <TableBody>
            {list.data.contacts.map((p) => (
              <TableRow key={p.phone} data-testid="contact-row">
                <TableCell>{p.name || "—"}</TableCell><TableCell className="font-mono text-xs">{p.phone}</TableCell>
                <TableCell className="text-center"><Checkbox checked={p.whatsapp} aria-label={`WhatsApp offers for ${p.name || p.phone}`} onCheckedChange={(c) => opt.mutate({ phone: p.phone, name: p.name, whatsapp: c === true })} /></TableCell>
                <TableCell>{p.telegram ? <Button size="sm" variant="outline" onClick={() => opt.mutate({ phone: p.phone, telegram: false })}>Linked · unlink</Button>
                  : <Button size="sm" variant="outline" disabled={!telegramReady} onClick={() => void link(p)} data-testid="link-telegram">Link Telegram</Button>}</TableCell>
              </TableRow>))}
          </TableBody></Table>)}
      <Dialog open={!!code} onOpenChange={(o) => !o && setCode(null)}>
        <DialogContent><DialogHeader><DialogTitle>Link Telegram for {code?.person.name || code?.person.phone}</DialogTitle>
          <DialogDescription>Ask the customer to open {code?.bot ? <a className="underline" href={`https://t.me/${code.bot}`} target="_blank" rel="noreferrer">@{code.bot}</a> : "your bot"} in Telegram and send this code. It works for one day.</DialogDescription></DialogHeader>
          <p className="select-all text-center font-mono text-2xl tracking-widest" data-testid="customer-code">{code?.code}</p></DialogContent>
      </Dialog>
    </div>
  );
}
