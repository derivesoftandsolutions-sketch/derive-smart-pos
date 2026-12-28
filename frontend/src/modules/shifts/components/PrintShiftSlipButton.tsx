"use client";
import { Printer } from "lucide-react";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { useAuth } from "@/store/auth.store";
import { usePrintSlip } from "@/modules/printing/api";
import { useStore } from "@/modules/store/api";
import { shiftSlip } from "../slip";
import type { Shift } from "../types";

/** Prints the shift summary on the receipt printer, for the cashier and the owner to sign. */
export function PrintShiftSlipButton({ shift, className }: { shift: Shift; className?: string }) {
  const print = usePrintSlip();
  const shop = useStore().data?.name ?? "";
  const allowed = useAuth((s) => s.can("printing.print"));
  if (!allowed) return null;
  return <LoadingButton type="button" variant="outline" className={className} isLoading={print.isPending} loadingText="Printing…" onClick={() => print.mutate(shiftSlip(shift, shop))} data-testid="print-shift-slip"><Printer className="mr-2 h-4 w-4" />Print slip</LoadingButton>;
}
