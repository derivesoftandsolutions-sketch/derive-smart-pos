"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { type Supplier, useCreateSupplier, useUpdateSupplier } from "../api";

/** Add a supplier, or (with `supplier`) change one. */
export function SupplierFormDialog({ open, onClose, supplier, onSaved }: { open: boolean; onClose: () => void; supplier?: Supplier; onSaved?: (s: Supplier) => void }) {
  const create = useCreateSupplier();
  const update = useUpdateSupplier(supplier?.id ?? "");
  const [f, setF] = useState({ name: "", phone: "", address: "", gstin: "" });
  useEffect(() => {
    if (open) setF({ name: supplier?.name ?? "", phone: supplier?.phone ?? "", address: supplier?.address ?? "", gstin: supplier?.gstin ?? "" });
  }, [open, supplier]);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF((v) => ({ ...v, [k]: e.target.value }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      const saved = supplier ? (await update.mutateAsync(f)).supplier : (await create.mutateAsync(f)).supplier;
      toast.success(supplier ? "Supplier saved" : "Supplier added");
      onSaved?.(saved); onClose();
    } catch { /* the error toast was shown by the hook */ }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader><DialogTitle>{supplier ? "Change supplier" : "New supplier"}</DialogTitle><DialogDescription>Only the name is needed.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-2"><Label htmlFor="sname">Name</Label><Input id="sname" value={f.name} maxLength={80} onChange={set("name")} autoFocus /></div>
          <div className="space-y-2"><Label htmlFor="sphone">Mobile number (optional)</Label><Input id="sphone" inputMode="tel" value={f.phone} onChange={set("phone")} placeholder="10 digits" /></div>
          <div className="space-y-2"><Label htmlFor="sgst">GSTIN (optional)</Label><Input id="sgst" value={f.gstin} maxLength={15} onChange={set("gstin")} placeholder="33ABCDE1234F1Z5" /></div>
          <div className="space-y-2"><Label htmlFor="saddr">Address (optional)</Label><Input id="saddr" value={f.address} maxLength={200} onChange={set("address")} /></div>
          <LoadingButton type="submit" isLoading={create.isPending || update.isPending} className="w-full">{supplier ? "Save" : "Add supplier"}</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
