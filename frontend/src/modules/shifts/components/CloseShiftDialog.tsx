"use client";
import { useState } from "react";
import { toast } from "sonner";
import { rupees } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { PrintShiftSlipButton } from "./PrintShiftSlipButton";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Textarea } from "@/components/ui/textarea";
import { useCloseShift } from "../api";
import type { Shift } from "../types";

const NOTES = [500, 200, 100, 50, 20, 10];       // rupee notes and coins the cashier counts
const COINS = [5, 2, 1];

/** Count the drawer: type how many of each note and coin, or just the total. The expected amount is NOT shown first, so the count is honest. */
/** Stays mounted when the shift closes, so the result can be shown after the page goes back to "Start your shift". */
export function CloseShiftDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const close = useCloseShift();
  const [count, setCount] = useState<Record<number, string>>({});
  const [total, setTotal] = useState("");
  const [note, setNote] = useState("");
  const [done, setDone] = useState<Shift | null>(null);
  const counted = Object.entries(count).reduce((a, [d, n]) => a + Number(d) * (parseInt(n, 10) || 0), 0) * 100;
  const typed = total.trim() === "" ? null : Math.round(Number(total) * 100);
  const final = typed !== null && Number.isFinite(typed) && typed >= 0 ? typed : counted;
  async function submit() {
    try { setDone((await close.mutateAsync({ counted_paise: final, note })).shift); } catch { /* shown by the hook */ }
  }
  function finish() { setDone(null); setCount({}); setTotal(""); setNote(""); onClose(); }
  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) finish(); }}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
        {done ? (
          <>
            <DialogHeader><DialogTitle>Shift closed</DialogTitle><DialogDescription>Counted {rupees(done.counted_paise ?? 0)}, should be {rupees(done.expected_paise ?? 0)}.</DialogDescription></DialogHeader>
            <p className={`text-lg font-bold ${done.verdict === "exact" ? "text-emerald-600" : "text-destructive"}`} data-testid="close-result">
              {done.verdict === "exact" ? "The drawer is exact." : done.verdict === "short" ? `Short by ${rupees(-(done.difference_paise ?? 0))}` : `Extra ${rupees(done.difference_paise ?? 0)}`}
            </p>
            <PrintShiftSlipButton shift={done} />
            <Button onClick={finish}>Done</Button>
          </>
        ) : (
          <>
            <DialogHeader><DialogTitle>Close shift</DialogTitle><DialogDescription>Count the cash in the drawer, including the float.</DialogDescription></DialogHeader>
            <div className="grid grid-cols-3 gap-2">
              {[...NOTES, ...COINS].map((d) => (
                <label key={d} className="space-y-1 text-xs text-muted-foreground">₹{d}
                  <Input inputMode="numeric" placeholder="0" value={count[d] ?? ""} onChange={(e) => setCount((c) => ({ ...c, [d]: e.target.value }))} />
                </label>
              ))}
            </div>
            <div className="space-y-1"><label className="text-xs text-muted-foreground" htmlFor="ctotal">Or type the total counted</label>
              <Input id="ctotal" inputMode="decimal" placeholder={rupees(counted)} value={total} onChange={(e) => setTotal(e.target.value)} /></div>
            <p className="text-sm">Counted: <b data-testid="counted-total">{rupees(final)}</b></p>
            <Textarea rows={2} maxLength={200} placeholder="Note (needed when the drawer is not exact)" aria-label="Note" value={note} onChange={(e) => setNote(e.target.value)} />
            <div className="flex gap-2"><LoadingButton isLoading={close.isPending} onClick={submit} data-testid="close-shift">Close shift</LoadingButton><Button variant="outline" onClick={finish}>Cancel</Button></div>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
