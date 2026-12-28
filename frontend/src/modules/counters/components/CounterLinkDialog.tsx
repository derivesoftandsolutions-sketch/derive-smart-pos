"use client";
import { useEffect, useState } from "react";
import { Check, Copy, MessageCircle, Share2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { qrPng } from "@/lib/qr";

/** The link for one counter, shown once: a QR to scan with the phone or tablet, and the link to copy or send. */
export function CounterLinkDialog({ open, onClose, name, link, alt, daily, address }: { address: string; open: boolean; onClose: () => void; name: string; link: string; alt: string; daily: boolean }) {
  const [qr, setQr] = useState("");
  const [copied, setCopied] = useState(false);
  useEffect(() => { if (open && link) void qrPng(link, 320, { level: "M" }).then(setQr); else setQr(""); setCopied(false); }, [open, link]);
  const canShare = typeof navigator !== "undefined" && "share" in navigator;
  async function copy() {
    try { await navigator.clipboard.writeText(link); setCopied(true); toast.success("Link copied"); }
    catch { toast.error("Could not copy. Select the link and copy it by hand."); }
  }
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="sm:max-w-md" data-testid="link-dialog">
        <DialogHeader><DialogTitle>Connect {name}</DialogTitle>
          <DialogDescription>Open this link on the phone, tablet or monitor that will be {name}. It connects that one device. Then the cashier signs in with their own email and password.</DialogDescription></DialogHeader>
        <div className="flex flex-col items-center gap-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <p className="text-xs text-muted-foreground" data-testid="link-address">This computer&apos;s address now: <b>{address.replace(/^https?:\/\//, "")}</b></p>
          {qr ? <img src={qr} alt={`QR code to connect ${name}`} className="h-44 w-44 rounded-lg border bg-white p-2" data-testid="link-qr" /> : <div className="h-44 w-44 animate-pulse rounded-lg bg-muted" />}
          <input readOnly value={link} aria-label="Connection link" data-testid="link-text" onFocus={(e) => e.currentTarget.select()} className="w-full rounded-md border bg-muted px-3 py-2 text-xs" />
          <div className="flex w-full flex-wrap gap-2">
            <Button type="button" onClick={copy} className="flex-1" data-testid="link-copy">{copied ? <Check className="mr-2 h-4 w-4" /> : <Copy className="mr-2 h-4 w-4" />}Copy link</Button>
            <Button type="button" variant="outline" asChild className="flex-1"><a href={`https://wa.me/?text=${encodeURIComponent(`Connect to ${name}: ${link}`)}`} target="_blank" rel="noreferrer"><MessageCircle className="mr-2 h-4 w-4" />WhatsApp</a></Button>
            {canShare && <Button type="button" variant="outline" className="flex-1" onClick={() => void navigator.share({ title: name, url: link }).catch(() => undefined)}><Share2 className="mr-2 h-4 w-4" />Share</Button>}
          </div>
          {alt && <p className="w-full break-all text-xs text-muted-foreground" data-testid="link-alt">If the address does not open, try the name link instead:<br /><button type="button" className="mt-1 text-left underline underline-offset-2" onClick={() => void navigator.clipboard.writeText(alt).then(() => toast.success("Name link copied"))}>{alt}</button></p>}
          <ul className="w-full list-disc space-y-1 pl-5 text-xs text-muted-foreground">
            <li>The link works for one device and for 24 hours. If it is sent to the wrong person, make a new link.</li>
            <li>{daily ? "Daily use is on: this device stays connected every day until you disconnect it." : "This device stays connected until midnight. Turn on Daily use to keep it connected every day."}</li>
            <li>The phone must be on the same Wi-Fi as this computer.</li>
          </ul>
        </div>
      </DialogContent>
    </Dialog>
  );
}
