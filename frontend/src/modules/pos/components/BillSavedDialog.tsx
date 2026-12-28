"use client";
import { CheckCircle2 } from "lucide-react";
import { rupees } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { SendBillButton } from "@/modules/messaging/components/SendBillButton";
import { PrintReceiptButton } from "@/modules/printing/components/PrintReceiptButton";
import { PAY_LABEL } from "@/modules/sales/components/InvoiceDialog";
import type { Invoice } from "@/modules/sales/types";
import { pointsSentence } from "@/modules/sales/billText";

/** Shown right after a bill is saved: the number, the total and the change to give back. */
export function BillSavedDialog({ invoice, onClose }: { invoice: Invoice | null; onClose: () => void }) {
  return (
    <Dialog open={!!invoice} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-sm" data-testid="bill-saved">
        <DialogHeader className="items-center text-center">
          <CheckCircle2 className="h-12 w-12 text-emerald-600" />
          <DialogTitle>Bill {invoice?.number} saved</DialogTitle>
          <DialogDescription>{invoice ? `${rupees(invoice.total_paise)} by ${PAY_LABEL[invoice.pay_method].toUpperCase()}` : ""}</DialogDescription>
        </DialogHeader>
        {invoice && invoice.pay_method === "credit" && (
          <div className="rounded-lg bg-muted p-3 text-center" data-testid="on-udhaar"><p className="text-sm text-muted-foreground">On udhaar{invoice.customer_name && ` · ${invoice.customer_name}`}</p><p className="text-3xl font-bold text-destructive">{rupees(invoice.credit_paise)}</p></div>
        )}
        {invoice && invoice.change_paise !== null && (
          <div className="rounded-lg bg-muted p-3 text-center"><p className="text-sm text-muted-foreground">Give back</p><p className="text-3xl font-bold" data-testid="give-back">{rupees(invoice.change_paise)}</p></div>
        )}
        {invoice && pointsSentence(invoice) && <p className="rounded-lg bg-amber-500/10 p-2 text-center text-sm font-medium" data-testid="saved-points">⭐ {pointsSentence(invoice)}</p>}
        {invoice && <PrintReceiptButton id={invoice.id} className="h-11" />}
        {invoice && <SendBillButton invoiceId={invoice.id} phone={invoice.customer_phone} />}
        <Button className="h-11" autoFocus onClick={onClose}>New bill</Button>
      </DialogContent>
    </Dialog>
  );
}
