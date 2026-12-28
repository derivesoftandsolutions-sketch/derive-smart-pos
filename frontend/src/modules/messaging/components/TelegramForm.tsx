"use client";
import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { type ChannelInfo, FieldError, pollTelegram, useSaveChannel } from "../api";

/** Telegram: paste the bot token from BotFather, then send the shown code to the bot once so it knows the owner's chat. */
export function TelegramForm({ info }: { info: ChannelInfo }) {
  const save = useSaveChannel("telegram");
  const qc = useQueryClient();
  const [token, setToken] = useState("");
  const [error, setError] = useState("");
  const waiting = info.configured && info.state === "attention" && !!info.owner_code;

  // while the owner has not linked yet, look for their message every 4 seconds
  useEffect(() => {
    if (!waiting) return;
    const t = setInterval(() => { void pollTelegram().then((r) => { if (r.linked) { void qc.invalidateQueries({ queryKey: ["messaging"] }); toast.success("Setup success. A test message was sent to your Telegram."); } }).catch(() => undefined); }, 4000);
    return () => clearInterval(t);
  }, [waiting, qc]);

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setError("");
    try { const r = await save.mutateAsync({ token }); setToken(""); if (r.state === "connected") toast.success("Setup success."); }
    catch (err) { setError(err instanceof FieldError ? err.fields.token || err.message : "Could not save."); }
  }
  const bot = info.config?.bot_username;
  return (
    <div className="space-y-4" data-testid="tg-form">
      <form onSubmit={submit} className="space-y-3">
        <div className="space-y-1.5">
          <Label htmlFor="tg-token">Bot token</Label>
          <Input id="tg-token" data-testid="tg-token" type="password" autoComplete="off" spellCheck={false} value={token} onChange={(e) => setToken(e.target.value)}
            placeholder={info.token_hint ? `Saved (${info.token_hint}). Leave empty to keep it.` : "123456789:AAH…"} aria-invalid={!!error} />
          <p className={error ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>{error || "Open Telegram, message @BotFather, send /newbot, and paste the token it gives you."}</p>
        </div>
        <LoadingButton type="submit" isLoading={save.isPending} loadingText="Checking with Telegram…" disabled={!token && !info.configured} data-testid="tg-save">Save</LoadingButton>
      </form>
      {waiting && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm" data-testid="tg-link">
          <p className="font-medium">One more step: tell your bot who you are.</p>
          <p className="mt-1">Open {bot ? <a className="underline" href={`https://t.me/${bot}`} target="_blank" rel="noreferrer">@{bot}</a> : "your bot"} in Telegram and send this code. This page notices it by itself.</p>
          <p className="mt-2 select-all font-mono text-lg tracking-widest" data-testid="tg-code">{info.owner_code}</p>
        </div>)}
    </div>
  );
}
