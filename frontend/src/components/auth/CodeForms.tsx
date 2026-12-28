"use client";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ApiError, post } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";

const fail = (e: unknown, fallback: string) => toast.error(e instanceof ApiError ? e.message : fallback);

/** What the server said about the email it just tried to send. In development there may be no inbox, so the code is shown here. */
export function MailNotice({ sent, devCode, minutes }: { sent?: boolean; devCode?: string; minutes?: number }) {
  if (devCode) return <p className="rounded-md border border-amber-400/50 bg-amber-400/10 p-3 text-xs" data-testid="dev-code">Development: email is not set up, so no mail was sent. Your code is <b className="font-mono text-sm">{devCode}</b>. To send real emails, add your Gmail App Password to backend/.env.</p>;
  if (sent === false) return <p className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-xs" data-testid="mail-failed">The email could not be sent. Check the email settings in backend/.env, then press &quot;Send a new code&quot;.</p>;
  return <p className="text-xs text-muted-foreground">We emailed a 6-digit code{minutes ? ` (it works for ${minutes} minutes)` : ""}. Check your inbox and spam.</p>;
}

const CodeInput = ({ value, onChange }: { value: string; onChange: (v: string) => void }) => (
  <div className="space-y-2"><Label htmlFor="code">6-digit code</Label>
    <Input id="code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} pattern="[0-9]{6}" className="text-center font-mono text-lg tracking-[0.5em]" value={value}
      onChange={(e) => onChange(e.target.value.replace(/\D/g, ""))} required data-testid="code-input" /></div>
);

/** A "send again" button that waits between sends, like the server does. */
function ResendButton({ run, label = "Send a new code" }: { run: () => Promise<void>; label?: string }) {
  const [wait, setWait] = useState(60);
  useEffect(() => { if (wait <= 0) return; const t = setTimeout(() => setWait(wait - 1), 1000); return () => clearTimeout(t); }, [wait]);
  return <Button type="button" variant="link" className="w-full" disabled={wait > 0} data-testid="resend" onClick={async () => { try { await run(); setWait(60); } catch (e) { fail(e, "Could not send."); } }}>{wait > 0 ? `${label} (${wait}s)` : label}</Button>;
}

export function VerifyForm({ email, notice, onVerified, onBack }: { email: string; notice: { sent?: boolean; devCode?: string; minutes?: number }; onVerified: () => Promise<void> | void; onBack: () => void }) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState(notice);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try { await post("/accounts/verify-email/", { email, code }); toast.success("Email verified"); await onVerified(); } catch (err) { fail(err, "Could not verify."); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <p className="text-center text-sm">Code sent to <b className="break-all">{email}</b></p>
      <MailNotice {...info} />
      <CodeInput value={code} onChange={setCode} />
      <LoadingButton type="submit" className="w-full" isLoading={busy} disabled={code.length !== 6}>Verify email</LoadingButton>
      <ResendButton run={async () => { const r = await post<{ dev_code?: string }>("/accounts/resend/", { email }); setInfo({ sent: true, devCode: r.dev_code }); toast.success("A new code was sent"); }} />
      <Button type="button" variant="ghost" className="w-full" onClick={onBack}>Use a different email</Button>
    </form>
  );
}

export function ForgotForm({ initialEmail, onSent, onBack }: { initialEmail: string; onSent: (email: string, devCode?: string) => void; onBack: () => void }) {
  const [email, setEmail] = useState(initialEmail);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try { const r = await post<{ dev_code?: string }>("/accounts/forgot/", { email }); onSent(email, r.dev_code); } catch (err) { fail(err, "Could not send the code."); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <p className="text-sm text-muted-foreground">Type the email you sign in with. If it belongs to an owner, admin or manager, we email a code to choose a new password.</p>
      <div className="space-y-2"><Label htmlFor="fe">Email</Label><Input id="fe" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></div>
      <LoadingButton type="submit" className="w-full" isLoading={busy}>Send code</LoadingButton>
      <p className="text-center text-xs text-muted-foreground">Cashier? Ask your admin for a new password on the Manage People page.</p>
      <Button type="button" variant="ghost" className="w-full" onClick={onBack}>Back to sign in</Button>
    </form>
  );
}

export function ResetForm({ email, devCode, onDone, onBack }: { email: string; devCode?: string; onDone: () => void; onBack: () => void }) {
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [again, setAgain] = useState("");
  const [busy, setBusy] = useState(false);
  const mismatch = again !== "" && pw !== again;
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (mismatch) return;
    setBusy(true);
    try { await post("/accounts/reset/", { email, code, new_password: pw }); toast.success("Password changed. Sign in with the new one."); onDone(); } catch (err) { fail(err, "Could not change the password."); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={submit} className="space-y-4">
      <p className="text-center text-sm">If <b className="break-all">{email}</b> can be reset, a code is on its way.</p>
      {devCode ? <MailNotice devCode={devCode} /> : <MailNotice />}
      <CodeInput value={code} onChange={setCode} />
      <div className="space-y-2"><Label htmlFor="np">New password</Label><Input id="np" type="password" autoComplete="new-password" minLength={8} value={pw} onChange={(e) => setPw(e.target.value)} required /></div>
      <div className="space-y-2"><Label htmlFor="np2">New password again</Label><Input id="np2" type="password" autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} required />
        {mismatch && <p className="text-xs text-destructive">The two passwords are different.</p>}</div>
      <LoadingButton type="submit" className="w-full" isLoading={busy} disabled={code.length !== 6 || mismatch}>Change password</LoadingButton>
      <ResendButton label="Send the code again" run={async () => { await post("/accounts/forgot/", { email }); toast.success("If the email can be reset, a new code was sent."); }} />
      <Button type="button" variant="ghost" className="w-full" onClick={onBack}>Back to sign in</Button>
    </form>
  );
}

/** A new person asks to join an existing shop. They get an emailed code; the owner decides afterwards. */
export function RequestAccessForm({ onSent, onBack }: { onSent: (r: { email: string; sent?: boolean; dev_code?: string; expires_minutes?: number }, password: string) => void; onBack: () => void }) {
  const [v, setV] = useState({ name: "", email: "", password: "" });
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await post<{ email: string; sent?: boolean; dev_code?: string; expires_minutes?: number }>("/accounts/request-access/", { email: v.email, display_name: v.name, password: v.password });
      onSent(r, v.password);
    } catch (err) { fail(err, "Could not send the request."); } finally { setBusy(false); }
  }
  const set = (k: keyof typeof v) => (e: React.ChangeEvent<HTMLInputElement>) => setV((o) => ({ ...o, [k]: e.target.value }));
  return (
    <form onSubmit={submit} className="space-y-4" data-testid="request-form">
      <p className="text-sm text-muted-foreground">Ask to join this shop. We email you a code to prove your email, then the shop owner approves you and chooses your role.</p>
      <div className="space-y-2"><Label htmlFor="rq-name">Your name</Label><Input id="rq-name" value={v.name} onChange={set("name")} required autoComplete="name" /></div>
      <div className="space-y-2"><Label htmlFor="rq-email">Email</Label><Input id="rq-email" type="email" value={v.email} onChange={set("email")} required autoComplete="username" /></div>
      <div className="space-y-2"><Label htmlFor="rq-password">Password</Label><Input id="rq-password" type="password" value={v.password} onChange={set("password")} required autoComplete="new-password" />
        <p className="text-xs text-muted-foreground">At least 10 characters.</p></div>
      <LoadingButton type="submit" className="w-full" isLoading={busy}>Send the code</LoadingButton>
      <Button type="button" variant="ghost" className="w-full" onClick={onBack}>Back to sign in</Button>
    </form>
  );
}
