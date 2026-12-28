"use client";
import { useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { useCashMove } from "../api";

/** Cash put into the drawer (change from the bank) or taken out of it (paid for something, taken to the bank). */
export function CashMoveDialog({ kind, onClose }: { kind: "in" | "out" | null; onClose: () => void }) {
  const move = useCashMove();
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const paise = toPaise(amount);
  async function submit() {
    if (!kind || !paise) return;
    try { await move.mutateAsync({ kind, amount_paise: paise, reason }); } catch { return; }
    toast.success(kind === "in" ? "Cash put in" : "Cash taken out");
    setAmount(""); setReason(""); onClose();
  }
  return (
    <Dialog open={!!kind} onOpenChange={(o) => { if (!o) onClose(); }}>
      <DialogContent className="sm:max-w-sm">
        <DialogHeader><DialogTitle>{kind === "in" ? "Put cash in" : "Take cash out"}</DialogTitle><DialogDescription>{kind === "in" ? "Change or float added to the drawer." : "Cash paid for something, or taken to the bank."}</DialogDescription></DialogHeader>
        <div className="space-y-3">
          <Input inputMode="decimal" placeholder="Amount in rupees" aria-label="Amount" value={amount} onChange={(e) => setAmount(e.target.value)} autoFocus />
          <Input placeholder="Why? e.g. change from the bank" aria-label="Reason" maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="flex gap-2"><LoadingButton isLoading={move.isPending} disabled={!paise || reason.trim().length < 3} onClick={submit} data-testid="save-move">Save</LoadingButton><Button variant="outline" onClick={onClose}>Cancel</Button></div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
