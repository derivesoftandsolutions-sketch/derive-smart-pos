"use client";
import { useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { useAuth } from "@/store/auth.store";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { type Entry, useAccount, useAdjust, usePayment, useUpdateCustomer } from "../api";
import { CustomerFormDialog } from "./CustomerFormDialog";

const KIND: Record<Entry["kind"], string> = { sale: "Udhaar bill", sale_cancel: "Bill cancelled", sale_return: "Items returned", payment: "Payment received", adjust: "Correction", wallet_use: "Paid with store credit", wallet_back: "Store credit returned (bill cancelled)", return_cred: "Return added to store credit" };

/** One customer's account: what is owed, the statement, taking a payment; the manager can also change, hide or correct. */
export function CustomerDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const acct = useAccount(id ?? undefined);
  const manage = useAuth((s) => s.can("customers.manage"));
  const pay = usePayment(id ?? "");
  const adjust = useAdjust(id ?? "");
  const update = useUpdateCustomer(id ?? "");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("cash");
  const [note, setNote] = useState("");
  const [fix, setFix] = useState(false);
  const [fixAmount, setFixAmount] = useState("");
  const [fixNote, setFixNote] = useState("");
  const [editing, setEditing] = useState(false);
  const c = acct.data?.customer;

  async function receive(e: React.FormEvent) {
    e.preventDefault();
    const p = toPaise(amount);
    if (!p) return void toast.error("Amount received: type an amount like 500.");
    try { await pay.mutateAsync({ amount_paise: p, method, note }); } catch { return; }
    setAmount(""); setNote("");
  }
  async function correct(e: React.FormEvent) {
    e.preventDefault();
    const neg = fixAmount.trim().startsWith("-");
    const p = toPaise(fixAmount.trim().replace(/^-/, ""));
    if (!p) return void toast.error("Amount: type an amount like 200, or -200 to reduce what is owed.");
    try { await adjust.mutateAsync({ amount_paise: neg ? -p : p, note: fixNote }); } catch { return; }
    setFix(false); setFixAmount(""); setFixNote("");
  }

  return (
    <>
      <Dialog open={!!id} onOpenChange={(o) => { if (!o) { setFix(false); onClose(); } }}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl" data-testid="customer-dialog">
          <DialogHeader><DialogTitle>{c?.name ?? "Customer"}</DialogTitle><DialogDescription>{c ? [c.phone, c.address].filter(Boolean).join(" · ") || "No phone or address" : "Loading"}</DialogDescription></DialogHeader>
          {!c ? <Skeleton className="h-48 w-full" /> : (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg bg-muted p-3"><p className="text-sm text-muted-foreground">{c.balance_paise < 0 ? "Paid in advance" : "Owes"}</p>
                  <p className={`text-2xl font-bold ${c.balance_paise > 0 ? "text-destructive" : ""}`} data-testid="balance">{rupees(Math.abs(c.balance_paise))}</p></div>
                <div className="rounded-lg bg-muted p-3"><p className="text-sm text-muted-foreground">Credit limit</p><p className="text-2xl font-bold">{c.credit_limit_paise ? rupees(c.credit_limit_paise) : "None"}</p></div>
              </div>
              {!c.is_active && <Badge variant="secondary">Hidden: cannot buy on udhaar</Badge>}

              <form onSubmit={receive} className="space-y-2 rounded-lg border p-3">
                <p className="text-sm font-medium">Take a payment</p>
                <div className="grid gap-2 sm:grid-cols-[1fr_8rem_1fr_auto]">
                  <Input aria-label="Amount received" inputMode="decimal" placeholder="Amount" value={amount} onChange={(e) => setAmount(e.target.value)} />
                  <Select value={method} onValueChange={setMethod}><SelectTrigger aria-label="Paid by" className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="cash">Cash</SelectItem><SelectItem value="upi">UPI</SelectItem><SelectItem value="card">Card</SelectItem></SelectContent></Select>
                  <Input aria-label="Payment note" placeholder="Note (optional)" maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
                  <LoadingButton type="submit" isLoading={pay.isPending}>Receive</LoadingButton>
                </div>
                {c.balance_paise > 0 && <Button type="button" variant="link" className="h-auto p-0 text-xs" onClick={() => setAmount(String(c.balance_paise / 100))}>Fill the full amount owed</Button>}
              </form>

              <div className="max-h-64 overflow-y-auto rounded-lg border">
                <Table data-testid="statement">
                  <TableHeader><TableRow><TableHead>When</TableHead><TableHead>What</TableHead><TableHead className="text-right">Amount</TableHead></TableRow></TableHeader>
                  <TableBody>
                    {acct.data?.entries.length === 0 && <TableRow><TableCell colSpan={3} className="text-muted-foreground">Nothing yet.</TableCell></TableRow>}
                    {acct.data?.entries.map((e) => (
                      <TableRow key={e.id}>
                        <TableCell className="whitespace-nowrap">{when(e.at)}</TableCell>
                        <TableCell className="whitespace-normal">{KIND[e.kind]}{e.ref && ` ${e.ref}`}{e.method && ` (${e.method})`}{e.note && <span className="text-xs text-muted-foreground"> · {e.note}</span>}</TableCell>
                        <TableCell className={`text-right font-medium ${e.amount_paise > 0 ? "text-destructive" : "text-emerald-600"}`}>{e.amount_paise > 0 ? "+" : "-"}{rupees(Math.abs(e.amount_paise))}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              {manage && (
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" onClick={() => setEditing(true)}>Change details or limit</Button>
                  <Button variant="outline" onClick={() => setFix((v) => !v)}>Correct the account</Button>
                  <Button variant="outline" onClick={async () => { try { await update.mutateAsync({ is_active: !c.is_active }); } catch { /* toast shown */ } }}>{c.is_active ? "Hide customer" : "Show customer"}</Button>
                </div>
              )}
              {manage && fix && (
                <form onSubmit={correct} className="space-y-2 rounded-lg border p-3">
                  <p className="text-sm text-muted-foreground">For a write-off or a mistake. Use a minus to reduce what is owed (-200). The reason is kept in the statement.</p>
                  <div className="grid gap-2 sm:grid-cols-[8rem_1fr_auto]">
                    <Input aria-label="Correction amount" inputMode="decimal" placeholder="-200" value={fixAmount} onChange={(e) => setFixAmount(e.target.value)} />
                    <Input aria-label="Correction reason" placeholder="Reason" maxLength={200} value={fixNote} onChange={(e) => setFixNote(e.target.value)} />
                    <LoadingButton type="submit" isLoading={adjust.isPending} disabled={fixNote.trim().length < 3}>Save</LoadingButton>
                  </div>
                </form>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
      {c && <CustomerFormDialog open={editing} onClose={() => setEditing(false)} customer={c} canSetLimit={manage} />}
    </>
  );
}
