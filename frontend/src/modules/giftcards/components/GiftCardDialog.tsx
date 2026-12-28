"use client";
import { useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAdjustGiftCard, useExtendGiftCard, useGiftCard, useVoidGiftCard } from "../api";

const KIND: Record<string, string> = { issue: "Sold", use: "Spent on a bill", restore: "Bill cancelled: money back", give_back: "Goods returned: money back", adjust: "Corrected", void: "Card cancelled" };
export const STATE_LABEL = { active: "Active", empty: "Used up", expired: "Ended", void: "Cancelled" } as const;
const stamp = (s: string) => new Date(s).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "numeric", minute: "2-digit" });

/** One card: its balance and history, and (for the manager) cancel it, correct the balance or change its end date. */
export function GiftCardDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const { data } = useGiftCard(id ?? undefined);
  const adjust = useAdjustGiftCard(id ?? "");
  const extend = useExtendGiftCard(id ?? "");
  const cancel = useVoidGiftCard(id ?? "");
  const [amt, setAmt] = useState(""), [note, setNote] = useState(""), [until, setUntil] = useState(""), [reason, setReason] = useState(""), [refund, setRefund] = useState("none");
  const c = data?.card;
  async function doAdjust(e: React.FormEvent) {
    e.preventDefault();
    const neg = amt.trim().startsWith("-");
    const p = toPaise(amt.replace("-", ""));
    if (p === null || p === 0) return void toast.error("The change: an amount like 100 or -100.");
    try { await adjust.mutateAsync({ amount_paise: neg ? -p : p, note }); } catch { return; }
    setAmt(""); setNote(""); toast.success("Balance changed");
  }
  async function doVoid(e: React.FormEvent) {
    e.preventDefault();
    try { await cancel.mutateAsync({ reason, refund_method: refund === "none" ? "" : refund }); } catch { return; }
    setReason(""); toast.success("Card cancelled");
  }
  return (
    <Dialog open={!!id} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl" data-testid="gift-detail">
        <DialogHeader><DialogTitle>{c ? <span className="font-mono tracking-wider">{c.show_code}</span> : "Gift card"}</DialogTitle>
          <DialogDescription>{c && <>Sold {stamp(c.issued_at)} by {c.issued_by || "–"}{c.buyer_name && ` to ${c.buyer_name}`}{c.buyer_phone && ` · ${c.buyer_phone}`}</>}</DialogDescription></DialogHeader>
        {c && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-3xl font-bold" data-testid="gift-balance">{rupees(c.balance_paise)}</span>
              <span className="text-sm text-muted-foreground">of {rupees(c.initial_paise)}</span>
              <Badge variant={c.state === "active" ? "default" : "secondary"} data-testid="gift-state">{STATE_LABEL[c.state]}</Badge>
              <span className="text-sm text-muted-foreground">{c.expires_on ? `ends ${new Date(c.expires_on + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}` : "never ends"}</span>
            </div>
            <Table><TableHeader><TableRow><TableHead>When</TableHead><TableHead>What</TableHead><TableHead>Bill</TableHead><TableHead className="text-right">Amount</TableHead></TableRow></TableHeader>
              <TableBody>{data.entries.map((e) => <TableRow key={e.id}><TableCell>{stamp(e.at)}</TableCell><TableCell>{KIND[e.kind] ?? e.kind}{e.note && <div className="text-xs text-muted-foreground">{e.note}</div>}</TableCell>
                <TableCell>{e.kind === "issue" ? e.method.toUpperCase() : e.ref}</TableCell><TableCell className={`text-right ${e.amount_paise < 0 ? "text-destructive" : ""}`}>{e.amount_paise >= 0 ? "+" : "-"}{rupees(Math.abs(e.amount_paise))}</TableCell></TableRow>)}</TableBody></Table>
            {c.state !== "void" && (
              <div className="grid gap-4 sm:grid-cols-2">
                <form onSubmit={doAdjust} className="space-y-2 rounded-md border p-3"><p className="text-sm font-medium">Correct the balance</p>
                  <Input aria-label="Change" inputMode="decimal" placeholder="+100 or -100" value={amt} onChange={(e) => setAmt(e.target.value)} />
                  <Input aria-label="Why" placeholder="Why (needed)" value={note} onChange={(e) => setNote(e.target.value)} />
                  <LoadingButton type="submit" size="sm" variant="outline" isLoading={adjust.isPending}>Save</LoadingButton></form>
                <div className="space-y-4">
                  <div className="space-y-2 rounded-md border p-3"><p className="text-sm font-medium">Change the end date</p>
                    <div className="flex gap-2"><Input aria-label="New end date" type="date" value={until} onChange={(e) => setUntil(e.target.value)} />
                      <LoadingButton size="sm" variant="outline" isLoading={extend.isPending} disabled={!until} onClick={() => extend.mutate({ expires_on: until }, { onSuccess: () => toast.success("Saved") })}>Save</LoadingButton></div></div>
                  <form onSubmit={doVoid} className="space-y-2 rounded-md border border-destructive/40 p-3"><p className="text-sm font-medium">Cancel this card</p>
                    <Input aria-label="Reason" placeholder="Why (needed)" value={reason} onChange={(e) => setReason(e.target.value)} />
                    <Select value={refund} onValueChange={setRefund}><SelectTrigger className="w-full" aria-label="Money back"><SelectValue /></SelectTrigger>
                      <SelectContent><SelectItem value="none">No money handed back</SelectItem><SelectItem value="cash">Hand back {rupees(c.balance_paise)} in cash</SelectItem><SelectItem value="upi">Send back by UPI</SelectItem><SelectItem value="card">Refund to the customer's card</SelectItem></SelectContent></Select>
                    <LoadingButton type="submit" size="sm" variant="destructive" isLoading={cancel.isPending} data-testid="gift-void">Cancel card</LoadingButton></form>
                </div>
              </div>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
