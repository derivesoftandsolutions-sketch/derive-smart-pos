"use client";
import { useState } from "react";
import { toast } from "sonner";
import { post, ApiError } from "@/lib/api";
import { useAuth } from "@/store/auth.store";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { PageHeader } from "@/components/shared/PageHeader";

export default function AccountPage() {
  const { user, refresh } = useAuth();
  const [pw, setPw] = useState({ current: "", next: "" });
  const [em, setEm] = useState({ password: "", email: "" });
  const [busy, setBusy] = useState("");
  const run = async (key: string, fn: () => Promise<unknown>, ok: string, reset: () => void) => {
    setBusy(key);
    try { await fn(); toast.success(ok); reset(); await refresh(); } catch (e) { toast.error(e instanceof ApiError ? e.message : "Failed."); } finally { setBusy(""); }
  };
  return (
    <>
      <PageHeader title="My Account" description={`${user?.display_name} · ${user?.email}`} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="text-base">Change password</CardTitle><CardDescription>Your other sign-ins end when you change it.</CardDescription></CardHeader>
          <CardContent><form className="space-y-3" onSubmit={(e) => { e.preventDefault(); void run("pw", () => post("/accounts/password/", { current: pw.current, new: pw.next }), "Password changed", () => setPw({ current: "", next: "" })); }}>
            <div className="space-y-1"><Label htmlFor="cp">Current password</Label><Input id="cp" type="password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} required /></div>
            <div className="space-y-1"><Label htmlFor="np">New password</Label><Input id="np" type="password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} required /></div>
            <LoadingButton type="submit" isLoading={busy === "pw"}>Change password</LoadingButton>
          </form></CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="text-base">Change sign-in email</CardTitle><CardDescription>Asks for your password first.</CardDescription></CardHeader>
          <CardContent><form className="space-y-3" onSubmit={(e) => { e.preventDefault(); void run("em", () => post("/accounts/email/", em), "Email changed", () => setEm({ password: "", email: "" })); }}>
            <div className="space-y-1"><Label htmlFor="ne">New email</Label><Input id="ne" type="email" value={em.email} onChange={(e) => setEm({ ...em, email: e.target.value })} required /></div>
            <div className="space-y-1"><Label htmlFor="ep">Password</Label><Input id="ep" type="password" value={em.password} onChange={(e) => setEm({ ...em, password: e.target.value })} required /></div>
            <LoadingButton type="submit" isLoading={busy === "em"}>Change email</LoadingButton>
          </form></CardContent>
        </Card>
      </div>
    </>
  );
}
