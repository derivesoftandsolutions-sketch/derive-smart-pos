"use client";
import Link from "next/link";
import { CalendarClock } from "lucide-react";
import { useAuth } from "@/store/auth.store";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { useCaStatus } from "../api";
import { dueText } from "./CaCard";

/** Dashboard reminder: shows from 2 days before the day the bills are due to the CA, until they are sent. */
export function CaReminder() {
  const can = useAuth((s) => s.can("reports.view"));
  const { data: s } = useCaStatus(can);
  if (!can || !s || !["soon", "due", "overdue"].includes(s.state)) return null;
  const when = s.state === "overdue" ? `were due on ${dueText(s.due)}` : s.state === "due" ? "are due today" : `are due on ${dueText(s.due)} (in ${s.days_left} day${s.days_left === 1 ? "" : "s"})`;
  return (
    <Alert className="mb-4" variant={s.state === "overdue" ? "destructive" : "default"} data-testid="ca-reminder">
      <CalendarClock className="h-4 w-4" />
      <AlertTitle>Send the bills to {s.ca_name || "your CA"}</AlertTitle>
      <AlertDescription className="flex flex-wrap items-center gap-3"><span>The bills of {s.period.label} {when}.</span>{s.error && <span>{s.error}</span>}
        <Button size="sm" asChild><Link href="/admin/gst">Open GST</Link></Button></AlertDescription>
    </Alert>
  );
}
