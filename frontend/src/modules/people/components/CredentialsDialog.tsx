"use client";
import { useEffect, useState } from "react";
import { Check, Copy, MessageCircle, Share2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { type Credentials, credentialsText } from "../api";

/** Shown once after a cashier is made or a password is reset: the password is not stored anywhere readable, so this is the only time it can be shared. */
export function CredentialsDialog({ creds, title, onClose }: { creds: Credentials | null; title: string; onClose: () => void }) {
  const [origin, setOrigin] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => { setOrigin(window.location.origin); setCopied(false); }, [creds]);
  if (!creds) return null;
  const text = credentialsText(creds, origin);
  const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";
  async function copy() {
    try { await navigator.clipboard.writeText(text); setCopied(true); toast.success("Copied"); } catch { toast.error("Could not copy. Select the text and copy it."); }
  }
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md" data-testid="credentials">
        <DialogHeader><DialogTitle>{title}</DialogTitle><DialogDescription>Give these to {creds.name}. The password is shown only now and must be changed at the first sign-in.</DialogDescription></DialogHeader>
        <dl className="space-y-3 rounded-lg border bg-muted/40 p-4 text-sm">
          <div><dt className="text-xs text-muted-foreground">Login id</dt><dd className="select-all break-all font-mono text-base font-semibold" data-testid="cred-login">{creds.loginId}</dd></div>
          <div><dt className="text-xs text-muted-foreground">One-time password</dt><dd className="select-all font-mono text-base font-semibold" data-testid="cred-password">{creds.password}</dd></div>
        </dl>
        <p className="text-xs text-muted-foreground">She or he can sign in on a computer, tablet or phone with these. For billing on a phone or tablet, make a counter link on the Counters page.</p>
        <div className="grid gap-2 sm:grid-cols-3">
          <Button onClick={copy} variant="outline" data-testid="cred-copy">{copied ? <Check className="mr-1.5 h-4 w-4" /> : <Copy className="mr-1.5 h-4 w-4" />}Copy</Button>
          {canShare && <Button variant="outline" onClick={() => navigator.share({ title: "Derive POS login", text }).catch(() => undefined)}><Share2 className="mr-1.5 h-4 w-4" />Share</Button>}
          <Button asChild variant="outline"><a href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noreferrer"><MessageCircle className="mr-1.5 h-4 w-4" />WhatsApp</a></Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
