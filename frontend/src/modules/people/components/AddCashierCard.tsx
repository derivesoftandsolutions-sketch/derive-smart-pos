"use client";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, post } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import type { User } from "@/types";
import { type Credentials, useCashierPreview } from "../api";

/** The login id is made by the system: first name + the next number + the shop's domain, like sam0001@rs.com. */
export function AddCashierCard({ onMade }: { onMade: (c: Credentials) => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [canCancel, setCanCancel] = useState(false);
  const preview = useCashierPreview(name);
  const make = useMutation({
    mutationFn: () => post<{ user: User; password: string }>("/accounts/cashiers/", { name, can_cancel_bill: canCancel }),
    onSuccess: (r) => {
      setName(""); setCanCancel(false);
      qc.invalidateQueries({ queryKey: ["users"] }); qc.invalidateQueries({ queryKey: ["cashier-preview"] }); qc.invalidateQueries({ queryKey: ["chat"] });
      onMade({ name: r.user.display_name, loginId: r.user.email, password: r.password });
    },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Could not add the cashier."),
  });
  const id = preview.data?.login_id;
  return (
    <Card className="mb-6" data-testid="add-cashier">
      <CardHeader><CardTitle className="text-base">Add a cashier</CardTitle><CardDescription>Type the cashier&apos;s name. The login id and a one-time password are made for you.</CardDescription></CardHeader>
      <CardContent>
        <form className="grid gap-4 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={(e) => { e.preventDefault(); make.mutate(); }}>
          <div className="space-y-1.5"><Label htmlFor="cn">Cashier name</Label><Input id="cn" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} placeholder="Sam" required autoComplete="off" /></div>
          <div className="space-y-1.5"><Label>Login id</Label>
            <div className="flex h-9 items-center rounded-md border bg-muted/40 px-3 font-mono text-sm" data-testid="login-preview">{id || <span className="text-muted-foreground">{preview.data ? `name${String(preview.data.number).padStart(4, "0")}@${preview.data.domain}` : "…"}</span>}</div></div>
          <LoadingButton type="submit" isLoading={make.isPending} loadingText="Adding…" disabled={!id}>Add cashier</LoadingButton>
          <label className="flex items-center gap-2 text-sm sm:col-span-3"><Checkbox checked={canCancel} onCheckedChange={(c) => setCanCancel(c === true)} />Can cancel bills and take returns</label>
        </form>
      </CardContent>
    </Card>
  );
}
