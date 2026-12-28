"use client";
import Link from "next/link";
import { AlertTriangle, BellRing, X } from "lucide-react";
import { useAuth } from "@/store/auth.store";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { useDevNotices, useLicence, useLicenceTick, useReadNotice } from "../api";

const dateText = (iso: string | null) => (iso ? new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");

/** On the dashboard: a warning when the subscription is near its end or over, and the developer's messages to this shop. */
export function LicenceBanner() {
  useLicenceTick();
  const canManage = useAuth((s) => s.can("settings.manage"));
  const lic = useLicence().data;
  const notices = useDevNotices().data?.filter((n) => !n.read) ?? [];
  const read = useReadNotice();
  if (!lic) return null;
  const link = canManage ? <Link href="/admin/subscription" className="underline">Open Subscription</Link> : <span>Please tell the owner.</span>;
  let warn: { title: string; text: React.ReactNode } | null = null;
  if (lic.mode === "grace") warn = { title: "Your subscription has ended", text: <>It ended on {dateText(lic.valid_until)}. Paid features stop on {dateText(lic.grace_until)}. {link}</> };
  else if (lic.mode === "expired") warn = { title: "Your subscription has ended", text: <>Paid features are switched off. Billing keeps working. {link}</> };
  else if (lic.mode === "suspended") warn = { title: "Your subscription is paused", text: <>Paid features are off until it is started again. Please contact Derive. {link}</> };
  else if (lic.mode === "invalid") warn = { title: "The licence on this computer could not be checked", text: <>{link}</> };
  else if (lic.mode === "active" && lic.days_left !== null && lic.days_left <= 14) warn = { title: `Your subscription ends in ${lic.days_left} day${lic.days_left === 1 ? "" : "s"}`, text: <>Valid until {dateText(lic.valid_until)}. Renew to keep all your features. {link}</> };
  return (
    <div className="mb-4 space-y-2" data-testid="licence-banner">
      {warn && <Alert variant={lic.mode === "active" ? "default" : "destructive"} data-testid="licence-warning"><AlertTriangle className="h-4 w-4" /><AlertTitle>{warn.title}</AlertTitle><AlertDescription>{warn.text}</AlertDescription></Alert>}
      {notices.map((n) => (
        <Alert key={n.id} data-testid="dev-notice"><BellRing className="h-4 w-4" /><AlertTitle className="flex items-center justify-between gap-2">{n.title}
          <Button variant="ghost" size="icon" className="h-6 w-6" aria-label="Mark as read" onClick={() => read.mutate(n.id)}><X className="h-4 w-4" /></Button></AlertTitle>
          <AlertDescription className="whitespace-pre-wrap">{n.body}</AlertDescription></Alert>))}
    </div>
  );
}
