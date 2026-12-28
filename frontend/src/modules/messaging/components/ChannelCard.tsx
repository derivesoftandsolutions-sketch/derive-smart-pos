"use client";
import { useEffect, useState } from "react";
import { MessageCircle, Pause, Play, Send, Trash2 } from "lucide-react";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { type ChannelInfo, useChannelAction } from "../api";
import { StateBadge } from "./StateBadge";
import { TelegramForm } from "./TelegramForm";
import { WhatsAppForm } from "./WhatsAppForm";

const COPY = {
  whatsapp: { title: "WhatsApp Business", icon: MessageCircle, blurb: "Send bills, offers and discounts from your own WhatsApp Business account. Meta charges your own account for the messages." },
  telegram: { title: "Telegram", icon: Send, blurb: "Send bills and offers on Telegram with your own bot. Telegram messages are free." },
} as const;

/** One channel: its state, the problem and the plain advice when something is wrong, the form, and Check / Pause / Disconnect. */
export function ChannelCard({ info }: { info: ChannelInfo }) {
  const a = useChannelAction(info.channel);
  const [editing, setEditing] = useState(!info.configured);
  const [asking, setAsking] = useState(false);
  useEffect(() => { if (info.state === "connected") setEditing(false); }, [info.state]);   // a finished setup closes the form
  const copy = COPY[info.channel];
  const Icon = copy.icon;
  const c = info.config ?? {};
  const showForm = editing || !info.configured;
  return (
    <Card data-testid={`channel-${info.channel}`}>
      <CardHeader>
        <div className="flex items-center justify-between gap-3">
          <CardTitle className="flex items-center gap-2 text-base"><Icon className="h-5 w-5" />{copy.title}</CardTitle>
          <StateBadge state={info.state} />
        </div>
        <CardDescription>{copy.blurb}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {info.state === "connected" && (c.display_number || c.bot_username) && (
          <p className="text-sm" data-testid="connected-as">Sending as <b>{c.verified_name || (c.bot_username && `@${c.bot_username}`)}</b>{c.display_number && ` · ${c.display_number}`}</p>)}
        {info.problem && info.state !== "off" && !(info.channel === "telegram" && info.owner_code) && (
          <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm" data-testid="problem"><p className="font-medium">{info.problem}</p>
            {info.advice && <p className="mt-1">{info.advice}</p>}<p className="mt-1 text-xs text-muted-foreground">Still stuck? Use the Help tab and we will look at it with you.</p></div>)}
        {(c.warnings ?? []).map((w) => <p key={w} className="text-xs text-amber-700 dark:text-amber-400" data-testid="warning">{w}</p>)}
        {showForm ? (info.channel === "whatsapp" ? <WhatsAppForm info={info} onDone={() => setEditing(false)} /> : <TelegramForm info={info} />) : null}
        {info.configured && (
          <div className="flex flex-wrap gap-2">
            <LoadingButton variant="outline" size="sm" isLoading={a.check.isPending} loadingText="Checking…" onClick={() => a.check.mutate()} data-testid="check">Check again</LoadingButton>
            <Button variant="outline" size="sm" onClick={() => setEditing((e) => !e)}>{showForm ? "Close" : "Change values"}</Button>
            <Button variant="outline" size="sm" onClick={() => a.pause.mutate(info.state !== "paused")} disabled={a.pause.isPending} data-testid="pause">
              {info.state === "paused" ? <><Play className="mr-1 h-4 w-4" />Resume</> : <><Pause className="mr-1 h-4 w-4" />Pause</>}</Button>
            <Button variant="outline" size="sm" className="text-destructive" onClick={() => setAsking(true)} data-testid="disconnect"><Trash2 className="mr-1 h-4 w-4" />Disconnect</Button>
          </div>)}
      </CardContent>
      <AlertDialog open={asking} onOpenChange={setAsking}>
        <AlertDialogContent>
          <AlertDialogHeader><AlertDialogTitle>Disconnect {copy.title}?</AlertDialogTitle>
            <AlertDialogDescription>Your saved token is deleted from this computer and nothing can be sent. Customers who agreed to messages stay on the list. You can connect again any time.</AlertDialogDescription></AlertDialogHeader>
          <AlertDialogFooter><AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction onClick={() => { a.disconnect.mutate(); setEditing(true); }} data-testid="confirm-disconnect">Disconnect</AlertDialogAction></AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </Card>
  );
}
