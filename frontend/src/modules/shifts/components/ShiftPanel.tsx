"use client";
import { useState } from "react";
import { ArrowDownToLine, ArrowUpFromLine, Lock, Play } from "lucide-react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { rupees } from "@/lib/utils";
import { useCurrentShift, useOpenShift } from "../api";
import { CashMoveDialog } from "./CashMoveDialog";
import { CloseShiftDialog } from "./CloseShiftDialog";
import { PrintShiftSlipButton } from "./PrintShiftSlipButton";
import { ShiftFigures } from "./ShiftFigures";

/** My shift: start it with a float, see the cash that should be in the drawer, put cash in or out, and close it with a count. */
export function ShiftPanel() {
  const cur = useCurrentShift();
  const open = useOpenShift();
  const [float, setFloat] = useState("");
  const [move, setMove] = useState<"in" | "out" | null>(null);
  const [closing, setClosing] = useState(false);
  if (cur.isLoading) return <Skeleton className="h-40 w-full max-w-2xl" />;
  const shift = cur.data;

  async function start() {
    const paise = float.trim() === "" ? 0 : toPaise(float);
    if (paise === null) { toast.error("Enter the float as an amount in rupees."); return; }
    try { await open.mutateAsync({ opening_paise: paise }); } catch { return; }
    setFloat(""); toast.success("Shift started");
  }

  const dialogs = (
    <>
      <CashMoveDialog kind={move} onClose={() => setMove(null)} />
      <CloseShiftDialog open={closing} onClose={() => setClosing(false)} />
    </>
  );
  if (!shift) {
    return (
      <>
      <Card className="max-w-2xl" data-testid="shift-start">
        <CardHeader><CardTitle className="text-base">Start your shift</CardTitle><CardDescription>Count the cash already in the drawer. That is your float.</CardDescription></CardHeader>
        <CardContent className="flex flex-wrap items-end gap-3">
          <Input inputMode="decimal" placeholder="Float in ₹ (0 if none)" className="w-full sm:w-56" aria-label="Float" value={float} onChange={(e) => setFloat(e.target.value)} />
          <LoadingButton isLoading={open.isPending} onClick={start} data-testid="open-shift"><Play className="mr-2 h-4 w-4" />Start shift</LoadingButton>
        </CardContent>
      </Card>
      {dialogs}
      </>
    );
  }
  return (
    <>
    <Card className="max-w-2xl" data-testid="shift-open">
      <CardHeader><CardTitle className="text-base">Your shift is open</CardTitle><CardDescription>Started {when(shift.opened_at)} with {rupees(shift.opening_paise)}</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <ShiftFigures shift={shift} />
        {!!shift.moves?.length && <ul className="space-y-1 text-sm text-muted-foreground">{shift.moves.map((m) => <li key={m.id}>{m.kind === "in" ? "In" : "Out"} {rupees(m.amount_paise)} · {m.reason}</li>)}</ul>}
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => setMove("in")} data-testid="cash-in"><ArrowDownToLine className="mr-2 h-4 w-4" />Cash in</Button>
          <Button variant="outline" onClick={() => setMove("out")} data-testid="cash-out"><ArrowUpFromLine className="mr-2 h-4 w-4" />Cash out</Button>
          <PrintShiftSlipButton shift={shift} />
          <Button onClick={() => setClosing(true)} data-testid="start-close"><Lock className="mr-2 h-4 w-4" />Close shift</Button>
        </div>
      </CardContent>
    </Card>
    {dialogs}
    </>
  );
}
