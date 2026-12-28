"use client";
import { Printer } from "lucide-react";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { usePrintReceipt } from "../api";

/** Prints one saved bill on the shop's receipt printer. A bill printed before comes out marked DUPLICATE COPY. */
export function PrintReceiptButton({ id, className, label = "Print receipt" }: { id: string; className?: string; label?: string }) {
  const print = usePrintReceipt();
  return <LoadingButton type="button" variant="outline" className={className} isLoading={print.isPending} loadingText="Printing…" onClick={() => print.mutate(id)} data-testid="print-receipt"><Printer className="mr-2 h-4 w-4" />{label}</LoadingButton>;
}
