"use client";
import { useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { type Entry, useAccount, useAdjust, usePay, useUpdateSupplier } from "../api";
import { SupplierFormDialog } from "./SupplierFormDialog";

const KIND: Record<Entry["kind"], string> = { purchase: "Purchase", purchase_cancel: "Purchase cancelled", payment: "Payment made", adjust: "Correction" };

/** One supplier's account: what you owe, the statement, paying them; also change, hide or correct. */
export function SupplierDialog({ id, onClose }: { id: string | null; onClose: () => void }) {
  const acct = useAccount(id ?? undefined);
  const pay = usePay(id ?? "");
  const adjust = useAdjust(id ?? "");
  const update = useUpdateSupplier(id ?? "");
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("cash");
  const [note, setNote] = useState("");
  const [fix, setFix] = useState(false);
  const [fixAmount, setFixAmount] = useState("");
  const [fixNote, setFixNote] = useState("");
  const [editing, setEditing] = useState(false);
  const s = acct.data?.supplier;

  async function paid(e: React.FormEvent) {
    e.preventDefault();
    const p = toPaise(amount);
    if (!p) return void toast.error("Amount paid: type an amount like 500.");
    try { await pay.mutateAsync({ amount_paise: p, method, note }); } catch { return; }
    setAmount(""); setNote("");
  }
  async function correct(e: React.FormEvent) {
    e.preventDefault();
    const neg = fixAmount.trim().startsWith("-");
    const p = toPaise(fixAmount.trim().replace(/^-/, ""));
    if (!p) return void toast.error("Amount: type an amount like 200, or -200 to reduce what you owe.");
    try { await adjust.mutateAsync({ amount_paise: neg ? -p : p, note: fixNote }); } catch { return; }
    setFix(false); setFixAmount(""); setFixNote("");
  }

  return (
    <>
      <Dialog open={!!id} onOpenChange={(o) => { if (!o) { setFix(false); onClose(); } }}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl" data-testid="supplier-dialog">
          <DialogHeader><DialogTitle>{s?.name ?? "Supplier"}</DialogTitle><DialogDescription>{s ? [s.phone, s.gstin, s.address].filter(Boolean).join(" · ") || "No phone or address" : "Loading"}</DialogDescription></DialogHeader>
          {!s ? <Skeleton className="h-48 w-full" /> : (
            <div className="space-y-4">
              <div className="rounded-lg bg-muted p-3"><p className="text-sm text-muted-foreground">{s.balance_paise < 0 ? "Supplier owes you (advance)" : "You owe"}</p>
                <p className={`text-2xl font-bold ${s.balance_paise > 0 ? "text-destructive" : ""}`} data-testid="supplier-balance">{rupees(Math.abs(s.balance_paise))}</p></div>
              {!s.is_active && <Badge variant="secondary">Hidden: cannot be chosen for new purchases</Badge>}
              <form onSubmit={paid} className="space-y-2 rounded-lg border p-3">
                <p className="text-sm font-medium">Pay the supplier</p>
                <div className="grid gap-2 sm:grid-cols-[1fr_8rem_1fr_auto]">
                  <Input aria-label="Amount paid" inputMode="decimal" placeholder="Amount" value={amount} onChange={(e) => setAmount(e.target.value)} />
                  <Select value={method} onValueChange={setMethod}><SelectTrigger aria-label="Paid by" className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectItem value="cash">Cash</SelectItem><SelectItem value="upi">UPI</SelectItem><SelectItem value="card">Card</SelectItem><SelectItem value="bank">Bank</SelectItem></SelectContent></Select>
                  <Input aria-label="Payment note" placeholder="Note (optional)" maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} />
                  <LoadingButton type="submit" isLoading={pay.isPending}>Pay</LoadingButton>
                </div>
                {s.balance_paise > 0 && <Button type="button" variant="link" className="h-auto p-0 text-xs" onClick={() => setAmount(String(s.balance_paise / 100))}>Fill the full amount owed</Button>}
              </form>
              <div className="max-h-64 overflow-y-auto rounded-lg border">
                <Table data-testid="supplier-statement">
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
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" onClick={() => setEditing(true)}>Change details</Button>
                <Button variant="outline" onClick={() => setFix((v) => !v)}>Correct the account</Button>
                <Button variant="outline" onClick={async () => { try { await update.mutateAsync({ is_active: !s.is_active }); } catch { /* toast shown */ } }}>{s.is_active ? "Hide supplier" : "Show supplier"}</Button>
              </div>
              {fix && (
                <form onSubmit={correct} className="space-y-2 rounded-lg border p-3">
                  <p className="text-sm text-muted-foreground">For a discount or a mistake. Use a minus to reduce what you owe (-200). The reason is kept in the statement.</p>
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
      {s && <SupplierFormDialog open={editing} onClose={() => setEditing(false)} supplier={s} />}
    </>
  );
}
