"use client";
import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { ArrowLeft, CheckCheck, ImagePlus, KeyRound, Send, X } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";
import { fadeUp } from "@/lib/motion";
import { useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { type ChatMessage, imageUrl, sendMessage, useThread } from "../api";

function Bubble({ m, onOpen }: { m: ChatMessage; onOpen: (id: string) => void }) {
  return (
    <motion.div {...fadeUp} className={cn("flex", m.mine ? "justify-end" : "justify-start")}>
      <div className={cn("max-w-[80%] rounded-2xl px-3 py-2 text-sm shadow-sm", m.mine ? "rounded-br-sm bg-primary text-primary-foreground" : "rounded-bl-sm border bg-card")} data-testid={m.mine ? "bubble-mine" : "bubble-theirs"}>
        {m.has_image && (
          <button type="button" onClick={() => onOpen(m.id)} className="mb-1 block" aria-label="Open picture">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={imageUrl(m.id, true)} alt="Shared picture" className="max-h-48 rounded-lg" />
          </button>
        )}
        {m.body && <p className="whitespace-pre-wrap break-words">{m.body}</p>}
        <p className={cn("mt-1 flex items-center justify-end gap-1 text-[11px]", m.mine ? "text-primary-foreground/70" : "text-muted-foreground")}>
          {new Date(m.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}{m.mine && <CheckCheck className={cn("h-3.5 w-3.5", m.read && "text-sky-300")} aria-label={m.read ? "Seen" : "Sent"} />}
        </p>
      </div>
    </motion.div>
  );
}

export function ChatWindow({ personId, onBack }: { personId: string; onBack: () => void }) {
  const qc = useQueryClient();
  const me = useAuth((s) => s.user);
  const thread = useThread(personId);
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const pick = useRef<HTMLInputElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const count = thread.data?.messages.length ?? 0;
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [count, personId]);
  useEffect(() => { qc.invalidateQueries({ queryKey: ["chat", "list"] }); qc.invalidateQueries({ queryKey: ["chat", "unread"] }); }, [qc, count, personId]);
  useEffect(() => { setText(""); setFile(null); }, [personId]);
  useEffect(() => { if (!file) { setPreview(null); return; } const u = URL.createObjectURL(file); setPreview(u); return () => URL.revokeObjectURL(u); }, [file]);

  const send = useMutation({
    mutationFn: (v: { body: string; file: File | null }) => sendMessage(personId, v.body, v.file),
    onSuccess: () => { setText(""); setFile(null); qc.invalidateQueries({ queryKey: ["chat"] }); },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Could not send."),
  });
  const submit = (e: React.FormEvent) => { e.preventDefault(); if ((text.trim() || file) && !send.isPending) send.mutate({ body: text, file }); };

  return (
    <div className="flex h-full min-h-0 flex-col" data-testid="chat-window">
      <div className="flex items-center gap-2 border-b px-3 py-2.5">
        <Button variant="ghost" size="icon" className="md:hidden" onClick={onBack} aria-label="Back to people"><ArrowLeft className="h-4 w-4" /></Button>
        <div className="min-w-0 flex-1"><p className="truncate font-medium" data-testid="chat-title">{thread.data?.person.name ?? "…"}</p><p className="text-xs capitalize text-muted-foreground">{thread.data?.person.role}</p></div>
        <Button variant="outline" size="sm" disabled={!me || send.isPending} onClick={() => me && send.mutate({ body: `My login id: ${me.email}`, file: null })} data-testid="share-login">
          <KeyRound className="mr-1.5 h-4 w-4" />Share my login id</Button>
      </div>
      <div className="min-h-0 flex-1 space-y-2 overflow-y-auto bg-muted/30 p-3" data-testid="chat-messages">
        {count === 0 && !thread.isLoading && <p className="py-10 text-center text-sm text-muted-foreground">No messages yet. Say hello.</p>}
        {thread.data?.messages.map((m) => <Bubble key={m.id} m={m} onOpen={setOpen} />)}
        <div ref={end} />
      </div>
      {preview && (
        <div className="flex items-center gap-2 border-t p-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={preview} alt="Picture to send" className="h-14 rounded-md" />
          <Button variant="ghost" size="icon" onClick={() => setFile(null)} aria-label="Remove picture"><X className="h-4 w-4" /></Button>
        </div>
      )}
      <form onSubmit={submit} className="flex items-center gap-2 border-t p-2">
        <input ref={pick} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" data-testid="chat-file" onChange={(e) => { setFile(e.target.files?.[0] ?? null); e.target.value = ""; }} />
        <Button type="button" variant="ghost" size="icon" onClick={() => pick.current?.click()} aria-label="Add a picture"><ImagePlus className="h-5 w-5" /></Button>
        <Input value={text} maxLength={1000} onChange={(e) => setText(e.target.value)} placeholder="Type a message" aria-label="Message" data-testid="chat-input" />
        <Button type="submit" size="icon" disabled={send.isPending || (!text.trim() && !file)} aria-label="Send" data-testid="chat-send"><Send className="h-4 w-4" /></Button>
      </form>
      <Dialog open={!!open} onOpenChange={(o) => !o && setOpen(null)}>
        <DialogContent className="sm:max-w-2xl"><DialogTitle className="sr-only">Picture</DialogTitle>
          {open && /* eslint-disable-next-line @next/next/no-img-element */ <img src={imageUrl(open)} alt="Shared picture" className="mx-auto max-h-[75vh] rounded-lg" />}
        </DialogContent>
      </Dialog>
    </div>
  );
}
