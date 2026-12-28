"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { toPaise } from "@/lib/pricing";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useGstSettings } from "@/modules/gst/api";
import { useGstStates } from "@/modules/store/api";
import { type Customer, useCreateCustomer, useUpdateCustomer } from "../api";

const NONE = "none";

/** Add a customer, or (with `customer`) change one. The credit limit is for the manager; 0 means no limit. */
export function CustomerFormDialog({ open, onClose, customer, canSetLimit = false, onSaved }: {
  open: boolean; onClose: () => void; customer?: Customer; canSetLimit?: boolean; onSaved?: (c: Customer) => void;
}) {
  const create = useCreateCustomer();
  const update = useUpdateCustomer(customer?.id ?? "");
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [address, setAddress] = useState("");
  const [limit, setLimit] = useState("");
  const [gstin, setGstin] = useState("");
  const [state, setState] = useState("");
  const gst = useGstSettings(open);
  const states = useGstStates();
  const showGst = !!gst.data?.enabled;
  useEffect(() => {
    if (!open) return;
    setName(customer?.name ?? ""); setPhone(customer?.phone ?? ""); setEmail(customer?.email ?? ""); setAddress(customer?.address ?? ""); setGstin(customer?.gstin ?? ""); setState(customer?.state_code ?? ""); setLimit(customer?.credit_limit_paise ? String(customer.credit_limit_paise / 100) : "");
  }, [open, customer]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const body: Partial<Customer> = { name, phone, email, address };
    if (showGst) { body.gstin = gstin; body.state_code = gstin.trim() ? "" : state; }
    if (canSetLimit) {
      const p = limit.trim() === "" ? 0 : toPaise(limit);
      if (p === null) return void toast.error("Credit limit: type an amount like 5000.");
      body.credit_limit_paise = p;
    }
    try {
      const saved = customer ? (await update.mutateAsync(body)).customer : (await create.mutateAsync(body)).customer;
      toast.success(customer ? "Customer saved" : "Customer added");
      onSaved?.(saved); onClose();
    } catch { /* the error toast was shown by the hook */ }
  }

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader><DialogTitle>{customer ? "Change customer" : "New customer"}</DialogTitle><DialogDescription>Name is needed. A mobile number or email helps you find the customer later.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-2"><Label htmlFor="cname">Name</Label><Input id="cname" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} autoFocus /></div>
          <div className="space-y-2"><Label htmlFor="cphone">Mobile number (optional)</Label><Input id="cphone" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="10 digits" /></div>
          <div className="space-y-2"><Label htmlFor="cemail">Email (optional)</Label><Input id="cemail" type="email" inputMode="email" value={email} maxLength={120} onChange={(e) => setEmail(e.target.value)} placeholder="name@example.com" /></div>
          <div className="space-y-2"><Label htmlFor="caddr">Address (optional)</Label><Input id="caddr" value={address} maxLength={200} onChange={(e) => setAddress(e.target.value)} /></div>
          {showGst && (
            <div className="space-y-3 rounded-md border p-3" data-testid="cust-gst">
              <div className="space-y-2"><Label htmlFor="cgstin">GSTIN (a business customer)</Label><Input id="cgstin" maxLength={15} value={gstin} onChange={(e) => setGstin(e.target.value.toUpperCase())} placeholder="15 characters" className="font-mono" />
                <p className="text-xs text-muted-foreground">Bills to this customer go into the B2B table. The first two digits set the state.</p></div>
              {!gstin.trim() && <div className="space-y-2"><Label htmlFor="cstate">State (empty = same as your shop)</Label>
                <Select value={state || NONE} onValueChange={(x) => setState(x === NONE ? "" : x)}>
                  <SelectTrigger id="cstate" className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent><SelectItem value={NONE}>Same state as the shop</SelectItem>{states.data?.map((s) => <SelectItem key={s.code} value={s.code}>{s.name} ({s.code})</SelectItem>)}</SelectContent>
                </Select></div>}
            </div>
          )}
          {canSetLimit && <div className="space-y-2"><Label htmlFor="climit">Credit limit in rupees (empty = no limit)</Label><Input id="climit" inputMode="decimal" value={limit} onChange={(e) => setLimit(e.target.value)} placeholder="5000" /></div>}
          <LoadingButton type="submit" isLoading={create.isPending || update.isPending} className="w-full">{customer ? "Save" : "Add customer"}</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
