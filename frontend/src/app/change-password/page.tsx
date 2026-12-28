"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, post } from "@/lib/api";
import { homeFor, useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Logo } from "@/components/shared/Logo";

/** The first sign-in with a password someone else chose (a new cashier, or a reset): the person picks their own before anything else opens. */
export default function ChangePasswordPage() {
  const router = useRouter();
  const { user, refresh, logout } = useAuth();
  const [f, setF] = useState({ current: "", next: "", again: "" });
  const mismatch = f.again !== "" && f.next !== f.again;
  const change = useMutation({
    mutationFn: () => post("/accounts/password/", { current: f.current, new: f.next }),
    onSuccess: async () => {
      toast.success("Password changed");
      await refresh();
      const u = useAuth.getState().user;
      router.replace(u ? homeFor(u) : "/auth");
    },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Could not change the password."),
  });
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-sm" data-testid="change-password">
        <CardHeader className="items-center text-center">
          <Logo className="h-10 w-10" />
          <CardTitle>Choose your own password</CardTitle>
          <CardDescription>{user ? `Hello ${user.display_name}. ` : ""}Replace the one-time password you were given. Use at least 8 characters.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (!mismatch) change.mutate(); }}>
            <div className="space-y-1"><Label htmlFor="cp0">One-time password</Label><Input id="cp0" type="password" autoComplete="current-password" value={f.current} onChange={set("current")} required /></div>
            <div className="space-y-1"><Label htmlFor="cp1">New password</Label><Input id="cp1" type="password" autoComplete="new-password" minLength={8} value={f.next} onChange={set("next")} required /></div>
            <div className="space-y-1"><Label htmlFor="cp2">New password again</Label><Input id="cp2" type="password" autoComplete="new-password" value={f.again} onChange={set("again")} required />
              {mismatch && <p className="text-xs text-destructive">The two passwords are different.</p>}</div>
            <LoadingButton type="submit" className="w-full" isLoading={change.isPending} loadingText="Saving…" disabled={mismatch}>Save and continue</LoadingButton>
            <Button type="button" variant="ghost" className="w-full" onClick={async () => { await logout(); router.replace("/auth"); }}>Sign out</Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
