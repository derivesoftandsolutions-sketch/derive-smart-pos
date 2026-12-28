"use client";
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, post } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";

const BLANK = { display_name: "", email: "", password: "", role: "manager" };

/** Managers and admins sign in with their own email and a password the owner chooses. Cashiers are added above. */
export function AddStaffCard() {
  const qc = useQueryClient();
  const [form, setForm] = useState(BLANK);
  const create = useMutation({
    mutationFn: () => post("/accounts/users/", form),
    onSuccess: () => { toast.success("Person added"); setForm(BLANK); qc.invalidateQueries({ queryKey: ["users"] }); },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Failed."),
  });
  const set = (k: keyof typeof BLANK) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });
  return (
    <Card className="mb-6">
      <CardHeader><CardTitle className="text-base">Add a manager or admin</CardTitle></CardHeader>
      <CardContent>
        <form className="grid gap-3 sm:grid-cols-5" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
          <div className="space-y-1"><Label htmlFor="un">Name</Label><Input id="un" value={form.display_name} onChange={set("display_name")} required /></div>
          <div className="space-y-1"><Label htmlFor="ue">Email</Label><Input id="ue" type="email" value={form.email} onChange={set("email")} required /></div>
          <div className="space-y-1"><Label htmlFor="up">Password</Label><Input id="up" type="password" value={form.password} onChange={set("password")} required /></div>
          <div className="space-y-1"><Label htmlFor="ur">Role</Label>
            <select id="ur" value={form.role} onChange={set("role")} className="h-9 w-full rounded-md border bg-transparent px-3 text-sm"><option value="manager">Manager</option><option value="admin">Admin</option></select></div>
          <div className="flex items-end"><LoadingButton className="w-full" isLoading={create.isPending} loadingText="Adding...">Add</LoadingButton></div>
        </form>
      </CardContent>
    </Card>
  );
}
