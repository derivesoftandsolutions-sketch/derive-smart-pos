"use client";
import { Link2, Monitor, QrCode, Trash2, Unplug } from "lucide-react";
import { motion } from "framer-motion";
import { listItem } from "@/lib/motion";
import { rupees } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Switch } from "@/components/ui/switch";
import { type Counter, type CounterStatus, useUpdateCounter } from "../api";

const LABEL: Record<CounterStatus, string> = { not_connected: "Waiting for a device", expired: "Link ended", offline: "Offline", online: "Connected", billing: "Billing now", off: "Switched off" };
const DOT: Record<CounterStatus, string> = { not_connected: "bg-amber-500", expired: "bg-amber-500", offline: "bg-muted-foreground", online: "bg-emerald-500", billing: "bg-emerald-500 animate-pulse", off: "bg-muted-foreground" };

const ago = (iso: string | null) => {
  if (!iso) return "never";
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  return s < 60 ? "just now" : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 86400 ? `${Math.round(s / 3600)} h ago` : new Date(iso).toLocaleDateString("en-IN");
};

/** One counter: who is on it right now, how it is doing today, and what the owner can do with it. */
export function CounterCard({ c, stale, onLink, onShow, onUnpair, onDelete }: { c: Counter; stale: boolean; onLink: () => void; onShow: () => void; onUnpair: () => void; onDelete: () => void }) {
  const update = useUpdateCounter();
  const live = c.status === "online" || c.status === "billing";
  return (
    <motion.div {...listItem} layout>
      <Card data-testid="counter-card" data-status={c.status}><CardContent className="space-y-3 p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0"><p className="flex items-center gap-2 font-medium"><Monitor className="h-4 w-4 shrink-0 text-muted-foreground" /><span className="truncate" data-testid="counter-name">{c.name}</span></p>
            <p className="mt-1 flex items-center gap-2 text-xs"><span className={`h-2 w-2 rounded-full ${DOT[c.status]}`} /><span data-testid="counter-status">{LABEL[c.status]}</span></p></div>
          <Switch checked={c.is_active} disabled={update.isPending} aria-label={`Switch ${c.name} on or off`} onCheckedChange={(v) => update.mutate({ id: c.id, is_active: v })} />
        </div>
        <div className="min-h-[3.5rem] space-y-1 text-sm">
          {live ? <>
            {c.signed_in && c.cashier
              ? <p data-testid="counter-cashier"><span className="text-muted-foreground">Cashier: </span><span className="font-medium">{c.cashier}</span></p>
              : <p className="text-xs text-muted-foreground" data-testid="counter-waiting">Device connected. Waiting for a cashier to sign in.</p>}
            <p className="text-xs text-muted-foreground">Today: {c.bills_today} bill{c.bills_today === 1 ? "" : "s"} · {rupees(c.sold_today_paise)}{c.last_bill_at && ` · last bill ${ago(c.last_bill_at)}`}</p>
          </> : c.status === "offline" ? <p className="text-xs text-muted-foreground">{c.last_cashier ? `${c.last_cashier} was last on it ` : "Last seen "}{ago(c.last_seen_at)}.</p>
            : c.status === "not_connected" ? <p className="text-xs text-muted-foreground">{c.link_open ? "Link made. Open it on the device." : "Make a link to connect a device."}</p>
            : c.status === "expired" ? <p className="text-xs text-muted-foreground">Today&apos;s connection has ended. Make a new link, or turn on Daily use.</p> : null}
          {c.device && <p className="text-xs text-muted-foreground">{c.device}</p>}
          {stale && <p className="text-xs font-medium text-amber-600" data-testid="counter-stale">Address changed: make a new link.</p>}
        </div>
        <label className="flex items-center gap-2 text-xs"><Checkbox checked={c.daily} onCheckedChange={(v) => update.mutate({ id: c.id, daily: v === true })} aria-label={`Daily use for ${c.name}`} />Daily use (stay connected every day)</label>
        <div className="flex flex-wrap gap-1">
          {c.link_open && <Button size="sm" variant="outline" className="h-8" onClick={onShow} data-testid="counter-show-qr"><QrCode className="mr-1 h-3.5 w-3.5" />Show QR</Button>}
          <Button size="sm" variant="outline" className="h-8" onClick={onLink} data-testid="counter-link"><Link2 className="mr-1 h-3.5 w-3.5" />{c.status === "not_connected" ? "Make link" : "New link"}</Button>
          {(c.status !== "not_connected") && <Button size="sm" variant="outline" className="h-8" onClick={onUnpair}><Unplug className="mr-1 h-3.5 w-3.5" />Disconnect</Button>}
          <Button size="sm" variant="outline" className="h-8 text-destructive" onClick={onDelete} aria-label={`Remove ${c.name}`}><Trash2 className="h-3.5 w-3.5" /></Button>
        </div>
      </CardContent></Card>
    </motion.div>
  );
}
