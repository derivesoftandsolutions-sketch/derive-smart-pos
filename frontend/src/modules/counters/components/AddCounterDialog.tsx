"use client";
import { useEffect, useState } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { type Counter, useCreateCounter } from "../api";

/** Make a counter and its first link. */
export function AddCounterDialog({ open, onClose, next, onMade, base }: { open: boolean; onClose: () => void; next: number; base: string; onMade: (c: Counter, token: string) => void }) {
  const create = useCreateCounter();
  const [name, setName] = useState("");
  const [daily, setDaily] = useState(true);
  useEffect(() => { if (open) { setName(`Counter ${next}`); setDaily(true); } }, [open, next]);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    let r;
    try { r = await create.mutateAsync({ name, daily, base }); } catch { return; }
    onClose();
    onMade(r.counter, r.token);
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md" data-testid="add-counter-form">
        <DialogHeader><DialogTitle>New counter</DialogTitle><DialogDescription>A counter is one phone, tablet or monitor used for billing.</DialogDescription></DialogHeader>
        <form onSubmit={submit} className="space-y-4">
          <div className="space-y-2"><Label htmlFor="cname">Counter name</Label><Input id="cname" value={name} maxLength={40} onChange={(e) => setName(e.target.value)} autoFocus /></div>
          <label className="flex items-start gap-2 text-sm"><Checkbox checked={daily} onCheckedChange={(c) => setDaily(c === true)} className="mt-0.5" data-testid="daily" />
            <span>Daily use<span className="block text-xs text-muted-foreground">Keep this device connected every day, so you do not make a new link each morning.</span></span></label>
          <LoadingButton type="submit" className="w-full" isLoading={create.isPending} loadingText="Making link…">Make link</LoadingButton>
        </form>
      </DialogContent>
    </Dialog>
  );
}
