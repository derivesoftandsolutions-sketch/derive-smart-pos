"use client";
import { useState } from "react";
import { Copy, KeyRound, PauseCircle, PlayCircle, Send, Unplug } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Checkbox } from "@/components/ui/checkbox";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { fetchSuggestion, useCancelSub, useConsoleSettings, usePlans, useRecordPayment, useSendNotice, useShop, useShopAction, useSubscribe } from "../api";
import { STATE_LABEL } from "./OverviewTab";

const d = (iso: string | null) => (iso ? new Date(iso.length > 10 ? iso : iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "–");
const METHODS = [["upi", "UPI"], ["cash", "Cash"], ["bank", "Bank"], ["card", "Card"], ["other", "Other"]] as const;

function PaymentFields({ amount, setAmount, method, setMethod, ref_, setRef }: { amount: string; setAmount: (v: string) => void; method: string; setMethod: (v: string) => void; ref_: string; setRef: (v: string) => void }) {
  return (
    <div className="grid gap-2 sm:grid-cols-3">
      <div className="space-y-1.5"><Label>Money received (₹)</Label><Input aria-label="Money received" inputMode="decimal" placeholder="0" value={amount} onChange={(e) => setAmount(e.target.value)} /></div>
      <div className="space-y-1.5"><Label>Paid by</Label><Select value={method} onValueChange={setMethod}><SelectTrigger className="w-full" aria-label="Paid by"><SelectValue /></SelectTrigger>
        <SelectContent>{METHODS.map(([v, l]) => <SelectItem key={v} value={v}>{l}</SelectItem>)}</SelectContent></Select></div>
      <div className="space-y-1.5"><Label>Reference</Label><Input aria-label="Payment reference" placeholder="UTR / receipt no." value={ref_} onChange={(e) => setRef(e.target.value)} /></div>
    </div>
  );
}

function SubscribeForm({ id }: { id: string }) {
  const plans = usePlans();
  const sub = useSubscribe(id);
  const [plan, setPlan] = useState("");
  const [when, setWhen] = useState("after");
  const [months, setMonths] = useState("");
  const [amount, setAmount] = useState(""), [method, setMethod] = useState("upi"), [ref, setRef] = useState("");
  const chosen = plans.data?.find((p) => p.code === plan);
  const allFeatures = useConsoleSettings().data?.features ?? [];
  const [extra, setExtra] = useState<string[]>([]);   // features given on top of the plan, for this shop only
  function submit(e: React.FormEvent) {
    e.preventDefault();
    const paise = amount.trim() === "" ? 0 : toPaise(amount);
    if (paise === null) return void toast.error("Money received: an amount like 4999.");
    sub.mutate({ plan, when, extra_features: extra.filter((k) => !chosen?.features.includes(k)), ...(months ? { months: Number(months) } : {}), ...(paise ? { amount_paise: paise, method, reference: ref } : {}) },
      { onSuccess: () => { toast.success("Subscription saved"); setAmount(""); setRef(""); setMonths(""); setExtra([]); } });
  }
  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border p-3" data-testid="subscribe-form"><p className="text-sm font-medium">Give a plan (new or renewal)</p>
      <div className="grid gap-2 sm:grid-cols-3">
        <div className="space-y-1.5"><Label>Plan</Label><Select value={plan} onValueChange={(v) => { setPlan(v); setAmount(String((plans.data?.find((p) => p.code === v)?.price_paise ?? 0) / 100 || "")); }}>
          <SelectTrigger className="w-full" aria-label="Plan" data-testid="plan-select"><SelectValue placeholder="Choose" /></SelectTrigger>
          <SelectContent>{plans.data?.filter((p) => p.is_active).map((p) => <SelectItem key={p.code} value={p.code}>{p.name} · {rupees(p.price_paise)}</SelectItem>)}</SelectContent></Select></div>
        <div className="space-y-1.5"><Label>Starts</Label><Select value={when} onValueChange={setWhen}><SelectTrigger className="w-full" aria-label="Starts"><SelectValue /></SelectTrigger>
          <SelectContent><SelectItem value="after">After the current plan ends (renewal)</SelectItem><SelectItem value="now">Today (replaces the current plan)</SelectItem></SelectContent></Select></div>
        <div className="space-y-1.5"><Label>Months</Label><Input aria-label="Months" inputMode="numeric" placeholder={chosen ? String(chosen.months) : "plan default"} value={months} onChange={(e) => setMonths(e.target.value)} /></div>
      </div>
      <PaymentFields amount={amount} setAmount={setAmount} method={method} setMethod={setMethod} ref_={ref} setRef={setRef} />
      <div className="space-y-1.5" data-testid="extra-features"><Label>Extra features for this shop only (on top of the plan)</Label>
        <div className="grid gap-1.5 sm:grid-cols-2">{allFeatures.map((f) => { const inPlan = !!chosen?.features.includes(f.key); return (
          <label key={f.key} className="flex items-center gap-2 text-sm"><Checkbox checked={inPlan || extra.includes(f.key)} disabled={inPlan} aria-label={`Extra ${f.label}`}
            onCheckedChange={(v) => setExtra((x) => (v === true ? [...x, f.key] : x.filter((k) => k !== f.key)))} />{f.label}{inPlan && <span className="text-xs text-muted-foreground">(in the plan)</span>}</label>); })}</div></div>
      <LoadingButton type="submit" size="sm" isLoading={sub.isPending} disabled={!plan} data-testid="subscribe-save">Save subscription</LoadingButton>
    </form>
  );
}

function MessageForm({ id }: { id: string }) {
  const send = useSendNotice();
  const [title, setTitle] = useState(""), [body, setBody] = useState(""), [kind, setKind] = useState("renewal");
  async function suggest() {
    const s = await fetchSuggestion(id);
    setTitle(s.title); setBody(s.body); setKind(s.kind);
  }
  return (
    <form className="space-y-2 rounded-lg border p-3" data-testid="shop-message" onSubmit={(e) => { e.preventDefault(); send.mutate({ title, body, kind, audience: "shops", shop_ids: [id] }, { onSuccess: () => { toast.success("Message sent. It shows in their POS."); setTitle(""); setBody(""); } }); }}>
      <div className="flex items-center justify-between"><p className="text-sm font-medium">Send a message to this shop</p><Button type="button" variant="outline" size="sm" onClick={suggest} data-testid="suggest">Write about their subscription</Button></div>
      <Input aria-label="Message title" placeholder="Title" maxLength={80} value={title} onChange={(e) => setTitle(e.target.value)} />
      <Textarea aria-label="Message text" rows={3} placeholder="Message" value={body} onChange={(e) => setBody(e.target.value)} />
      <LoadingButton type="submit" size="sm" isLoading={send.isPending} disabled={!title.trim() || !body.trim()}><Send className="mr-2 h-4 w-4" />Send</LoadingButton>
    </form>
  );
}

/** One shop: its key, plan and dates, payments, usage; give a plan, record money, pause, move to another computer, write to them. */
export function ShopDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const q = useShop(id);
  const s = q.data;
  const suspend = useShopAction(id ?? "", "suspend"), resume = useShopAction(id ?? "", "resume"), unbind = useShopAction(id ?? "", "unbind");
  const cancel = useCancelSub(id ?? "");
  const pay = useRecordPayment(id ?? "");
  const [amount, setAmount] = useState(""), [method, setMethod] = useState("upi"), [ref, setRef] = useState("");
  function record(e: React.FormEvent) {
    e.preventDefault();
    const paise = toPaise(amount);
    if (!paise) return void toast.error("Money received: an amount like 4999.");
    pay.mutate({ amount_paise: paise, method, reference: ref }, { onSuccess: () => { toast.success("Payment recorded"); setAmount(""); setRef(""); } });
  }
  return (
    <Dialog open={!!id} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[92vh] overflow-y-auto sm:max-w-3xl" data-testid="shop-dialog">
        <DialogHeader><DialogTitle>{s?.name ?? "Shop"}</DialogTitle><DialogDescription>{s ? [s.owner_name, s.phone, s.email, s.city].filter(Boolean).join(" · ") || "No contact details" : "Loading"}</DialogDescription></DialogHeader>
        {!s ? <Skeleton className="h-64 w-full" /> : (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-4 text-sm">
              <div><p className="text-muted-foreground">Status</p><Badge data-testid="shop-state">{STATE_LABEL[s.state]}</Badge></div>
              <div><p className="text-muted-foreground">Plan</p><p className="font-semibold">{s.plan || "–"}</p></div>
              <div><p className="text-muted-foreground">Valid until</p><p className="font-semibold">{d(s.ends_on)}{s.days_left !== null && <span className="ml-1 font-normal text-muted-foreground">({s.days_left} days)</span>}</p></div>
              <div><p className="text-muted-foreground">Paid in all</p><p className="font-semibold">{rupees(s.paid_paise)}</p></div>
            </div>
            <div className="flex flex-wrap items-center gap-2 rounded-lg bg-muted/50 p-3 text-sm">
              <KeyRound className="h-4 w-4" /><span className="font-mono tracking-wider" data-testid="shop-key">{s.activation_key}</span>
              <Button size="icon" variant="ghost" aria-label="Copy key" onClick={() => navigator.clipboard?.writeText(s.activation_key).then(() => toast.success("Key copied"))}><Copy className="h-4 w-4" /></Button>
              <span className="text-muted-foreground">{s.bound ? "In use on one computer" : "Not activated yet"} · last seen {d(s.last_seen_at)}{s.app_version && ` · v${s.app_version}`}</span>
              {s.bound && <Button size="sm" variant="outline" className="ml-auto" onClick={() => unbind.mutate()} title="Let this key be used on a new computer"><Unplug className="mr-2 h-4 w-4" />Move to a new computer</Button>}
            </div>
            <p className="text-sm text-muted-foreground" data-testid="shop-usage">Bills in 30 days <b className="text-foreground">{s.stats.bills_30d ?? "–"}</b> · users <b className="text-foreground">{s.stats.users ?? "–"}</b> · products <b className="text-foreground">{s.stats.products ?? "–"}</b> · last bill {s.stats.last_bill || "–"}</p>
            <SubscribeForm id={s.id} />
            <div className="grid gap-4 md:grid-cols-2">
              <div className="space-y-2"><p className="text-sm font-medium">Subscriptions</p>
                {s.subscriptions.length === 0 && <p className="text-sm text-muted-foreground">None yet.</p>}
                {s.subscriptions.map((x) => (<div key={x.id} className="flex items-center gap-2 rounded-md border p-2 text-sm" data-testid="sub-row"><span className="flex-1">{x.plan}<span className="block text-xs text-muted-foreground">{d(x.starts_on)} to {d(x.ends_on)}{x.extra_features.length > 0 && ` · extra: ${x.extra_features.join(", ")}`}</span></span>
                  {x.cancelled ? <Badge variant="secondary">Cancelled</Badge> : <Button size="sm" variant="ghost" onClick={() => cancel.mutate(x.id)}>Cancel</Button>}</div>))}</div>
              <div className="space-y-2"><p className="text-sm font-medium">Payments</p>
                {s.payments.length === 0 && <p className="text-sm text-muted-foreground">None yet.</p>}
                {s.payments.map((p) => <div key={p.id} className="flex justify-between rounded-md border p-2 text-sm" data-testid="pay-row"><span>{d(p.paid_on)} · {p.method.toUpperCase()}{p.reference && ` · ${p.reference}`}</span><b>{rupees(p.amount_paise)}</b></div>)}
                <form onSubmit={record} className="space-y-2 pt-1"><PaymentFields amount={amount} setAmount={setAmount} method={method} setMethod={setMethod} ref_={ref} setRef={setRef} />
                  <LoadingButton type="submit" size="sm" variant="outline" isLoading={pay.isPending}>Record a payment</LoadingButton></form></div>
            </div>
            <MessageForm id={s.id} />
            {s.notices.length > 0 && <div className="space-y-1 text-xs text-muted-foreground" data-testid="shop-notices"><p className="font-medium text-foreground">Messages sent</p>{s.notices.map((n) => <p key={n.id}>{n.title}: {n.read_at ? `read ${d(n.read_at)}` : n.delivered_at ? `delivered ${d(n.delivered_at)}` : "waiting for the next check-in"}</p>)}</div>}
            <div className="flex justify-end">{s.suspended
              ? <LoadingButton variant="outline" isLoading={resume.isPending} onClick={() => resume.mutate()}><PlayCircle className="mr-2 h-4 w-4" />Start again</LoadingButton>
              : <LoadingButton variant="destructive" isLoading={suspend.isPending} onClick={() => suspend.mutate()} data-testid="suspend"><PauseCircle className="mr-2 h-4 w-4" />Pause this shop</LoadingButton>}</div>
          </div>)}
      </DialogContent>
    </Dialog>
  );
}
