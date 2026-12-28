"use client";
import { useState } from "react";
import { rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { when } from "@/modules/sales/components/InvoiceDialog";
import { useShift, useShifts } from "../api";
import type { Shift } from "../types";
import { PrintShiftSlipButton } from "./PrintShiftSlipButton";
import { ShiftFigures } from "./ShiftFigures";

export function VerdictBadge({ s }: { s: Shift }) {
  if (s.status === "open") return <Badge variant="outline">Open</Badge>;
  if (s.verdict === "exact") return <Badge>Exact</Badge>;
  return <Badge variant="destructive">{s.verdict === "short" ? `Short ${rupees(-(s.difference_paise ?? 0))}` : `Extra ${rupees(s.difference_paise ?? 0)}`}</Badge>;
}

/** Past shifts, newest first; a person sees their own, a manager sees everyone's. */
export function ShiftHistory() {
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | undefined>();
  const list = useShifts("closed", offset);
  const detail = useShift(open);
  const total = list.data?.total ?? 0;
  return (
    <>
      <Card><CardContent className="p-0">
        <Table>
          <TableHeader><TableRow><TableHead>Who</TableHead><TableHead>Opened</TableHead><TableHead>Closed</TableHead><TableHead className="text-right">Should be</TableHead><TableHead className="text-right">Counted</TableHead><TableHead>Result</TableHead></TableRow></TableHeader>
          <TableBody>
            {list.isLoading && <TableRow><TableCell colSpan={6}><Skeleton className="h-6 w-full" /></TableCell></TableRow>}
            {list.data?.shifts.map((s) => (
              <TableRow key={s.id} className="cursor-pointer" onClick={() => setOpen(s.id)} data-testid="shift-row">
                <TableCell className="font-medium">{s.user_name}</TableCell><TableCell>{when(s.opened_at)}</TableCell><TableCell>{s.closed_at && when(s.closed_at)}</TableCell>
                <TableCell className="text-right">{rupees(s.expected_paise ?? 0)}</TableCell><TableCell className="text-right">{rupees(s.counted_paise ?? 0)}</TableCell><TableCell><VerdictBadge s={s} /></TableCell>
              </TableRow>
            ))}
            {list.data && !list.data.shifts.length && <TableRow><TableCell colSpan={6} className="py-8 text-center text-muted-foreground">No closed shifts yet.</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent></Card>
      {total > 25 && <div className="mt-3 flex justify-end gap-2"><Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 25))}>Previous</Button><Button variant="outline" size="sm" disabled={offset + 25 >= total} onClick={() => setOffset(offset + 25)}>Next</Button></div>}
      <Dialog open={!!open} onOpenChange={(o) => { if (!o) setOpen(undefined); }}>
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-lg">
          <DialogHeader><DialogTitle>{detail.data ? `Shift of ${detail.data.user_name}` : "Shift"}</DialogTitle><DialogDescription>{detail.data && `${when(detail.data.opened_at)} to ${detail.data.closed_at ? when(detail.data.closed_at) : "now"}`}</DialogDescription></DialogHeader>
          {detail.data ? (
            <div className="space-y-3">
              <ShiftFigures shift={detail.data} />
              <PrintShiftSlipButton shift={detail.data} />
              <p className="text-sm">Counted <b>{rupees(detail.data.counted_paise ?? 0)}</b> · <VerdictBadge s={detail.data} /></p>
              {detail.data.close_note && <p className="rounded-md bg-muted p-2 text-sm">{detail.data.close_note}</p>}
              {!!detail.data.moves?.length && <ul className="space-y-1 text-sm text-muted-foreground">{detail.data.moves.map((m) => <li key={m.id}>{m.kind === "in" ? "In" : "Out"} {rupees(m.amount_paise)} · {m.reason}</li>)}</ul>}
            </div>
          ) : <Skeleton className="h-40 w-full" />}
        </DialogContent>
      </Dialog>
    </>
  );
}
