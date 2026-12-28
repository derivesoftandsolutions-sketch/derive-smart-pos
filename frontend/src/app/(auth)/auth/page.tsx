"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { Code2, UserRound, UserPlus, Hourglass, ArrowLeft } from "lucide-react";
import { motion } from "framer-motion";
import { fadeUp } from "@/lib/motion";
import { ApiError, post } from "@/lib/api";
import { homeFor, useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { ThemeToggle } from "@/components/themes/ThemeToggle";
import { Logo } from "@/components/shared/Logo";
import { useDevice } from "@/modules/counters/api";
import { ForgotForm, RequestAccessForm, ResetForm, VerifyForm } from "@/components/auth/CodeForms";

type Door = "choose" | "user" | "setup" | "request" | "verify" | "pending" | "forgot" | "reset";
type Notice = { sent?: boolean; devCode?: string; minutes?: number };

export default function AuthPage() {
  const router = useRouter();
  const { login, quickLogin, setup, needsSetup, developerMode } = useAuth();
  const device = useDevice().data;
  // Everyone signs in with a login id and password. Only the developer account (developer mode on) has a one-click door.
  const [door, setDoor] = useState<Door>(!developerMode && needsSetup ? "setup" : "choose");
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [notice, setNotice] = useState<Notice>({});
  const [verifyFrom, setVerifyFrom] = useState<"setup" | "request">("setup");   // where "Use a different email" goes back to

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    try {
      await fn();
      const u = useAuth.getState().user;
      if (u) router.replace(homeFor(u));
    } catch (err) {
      if (err instanceof ApiError && err.code === "EMAIL_NOT_VERIFIED") {   // right password, email not proved yet: ask for the code and send a fresh one
        setNotice({}); setVerifyFrom("setup"); setDoor("verify");
        post<{ dev_code?: string }>("/accounts/resend/", { email }).then((r) => setNotice({ sent: true, devCode: r.dev_code })).catch(() => undefined);
        return;
      }
      toast.error(err instanceof ApiError ? err.message : "Could not sign in.");
    } finally {
      setBusy(false);
    }
  }

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    void run(async () => {
      if (door !== "setup") return login(email, password, "user");
      const r = await setup(email, name, password);
      if (r.verify) { setEmail(r.email ?? email); setNotice({ sent: r.sent, devCode: r.dev_code, minutes: r.expires_minutes }); setDoor("verify"); }
    });
  };

  const title = { choose: "Sign in", user: "Sign in as a user", setup: "Create the owner account", request: "Create an account", pending: "Waiting for approval", verify: "Verify your email", forgot: "Forgot password", reset: "Choose a new password" }[door];
  const subtitle = { choose: "Derive POS", setup: "First start: this person owns the shop's data.", user: "Enter your details", request: "Ask to join this shop", pending: "Your email is verified", verify: "One last step", forgot: "We will email you a code", reset: "Type the code and your new password" }[door];
  const back = () => setDoor("choose");

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-100 p-4 dark:bg-gray-900">
      <div className="absolute right-4 top-4"><ThemeToggle /></div>
      <motion.div {...fadeUp} className="w-full max-w-md">
        <Card>
          <CardHeader className="items-center text-center">
            <div className="mb-2 flex justify-center"><Logo className="h-12 w-12 text-xl" /></div>
            <CardTitle className="text-2xl">{title}</CardTitle>
            <CardDescription>{subtitle}</CardDescription>
            {device?.counter ? <p className="mt-1 rounded-full bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-700 dark:text-emerald-400" data-testid="device-counter">Billing counter: {device.counter.name}</p>
              : device?.require_link ? <p className="mt-1 text-center text-xs text-muted-foreground" data-testid="device-none">{device.why === "expired" ? "This device's counter link has ended. Ask the owner for a new one." : "Cashiers sign in on a connected counter. Ask the owner for a counter link."}</p> : null}
          </CardHeader>
          <CardContent>
            {door === "choose" && (
              <div className="space-y-3">
                <Button className="w-full" size="lg" disabled={busy} onClick={() => setDoor("user")}><UserRound className="mr-2 h-4 w-4" />Sign in as a user</Button>
                {developerMode ? (
                  <Button className="w-full" size="lg" variant="outline" disabled={busy} onClick={() => run(() => quickLogin("developer"))}><Code2 className="mr-2 h-4 w-4" />Sign in as a developer</Button>
                ) : (
                  <p className="pt-1 text-center text-xs text-muted-foreground">Developer sign-in is off.</p>
                )}
                {needsSetup
                  ? developerMode && <Button variant="link" className="w-full" onClick={() => setDoor("setup")}>Create the owner account</Button>
                  : <Button variant="outline" className="w-full" disabled={busy} onClick={() => setDoor("request")} data-testid="create-account"><UserPlus className="mr-2 h-4 w-4" />Create an account</Button>}
              </div>
            )}

            {(door === "setup" || door === "user") && (
              <form onSubmit={submit} className="space-y-4">
                {door === "setup" && <div className="space-y-2"><Label htmlFor="name">Your name</Label><Input id="name" value={name} onChange={(e) => setName(e.target.value)} required /></div>}
                <div className="space-y-2"><Label htmlFor="email">Email</Label><Input id="email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></div>
                <div className="space-y-2"><Label htmlFor="password">Password</Label><Input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></div>
                <LoadingButton type="submit" className="w-full" isLoading={busy}>{door === "setup" ? "Create owner" : "Sign in"}</LoadingButton>
                {door === "user" && <Button type="button" variant="link" className="w-full" onClick={() => setDoor("forgot")} data-testid="forgot-link">Forgot password?</Button>}
                {door === "user" && !needsSetup && <Button type="button" variant="link" className="w-full" onClick={() => setDoor("request")}>New here? Create an account</Button>}
                {(door === "user" || developerMode) && <Button type="button" variant="ghost" className="w-full" onClick={back}><ArrowLeft className="mr-2 h-4 w-4" />Back</Button>}
              </form>
            )}
            {door === "request" && (
              <RequestAccessForm onBack={() => setDoor("user")}
                onSent={(r, pw) => { setEmail(r.email); setPassword(pw); setNotice({ sent: r.sent, devCode: r.dev_code, minutes: r.expires_minutes }); setVerifyFrom("request"); setDoor("verify"); }} />
            )}
            {door === "verify" && (
              <VerifyForm email={email} notice={notice} onBack={() => setDoor(verifyFrom)}
                onVerified={async () => {
                  try { await login(email, password, "user"); await useAuth.getState().refresh(); const u = useAuth.getState().user; if (u) router.replace(homeFor(u)); }
                  catch (err) { setDoor(err instanceof ApiError && err.code === "ACCESS_PENDING" ? "pending" : "user"); }
                }} />
            )}
            {door === "pending" && (
              <div className="space-y-4 text-center" data-testid="pending">
                <Hourglass className="mx-auto h-10 w-10 text-muted-foreground" />
                <p className="text-sm">Thanks. The shop owner has been told. You can sign in as soon as they approve your request, and they will choose your role.</p>
                <Button className="w-full" onClick={() => { setPassword(""); setDoor("user"); }}>Back to sign in</Button>
              </div>
            )}
            {door === "forgot" && <ForgotForm initialEmail={email} onBack={() => setDoor("user")} onSent={(e, dev) => { setEmail(e); setNotice({ devCode: dev }); setDoor("reset"); }} />}
            {door === "reset" && <ResetForm email={email} devCode={notice.devCode} onBack={() => setDoor("user")} onDone={() => { setPassword(""); setDoor("user"); }} />}
          </CardContent>
        </Card>
      </motion.div>
    </div>
  );
}
