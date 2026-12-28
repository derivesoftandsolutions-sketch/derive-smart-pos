"use client";
import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, MonitorUp, PhoneOff, Send, Video, VideoOff } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type RoomInfo } from "../api";
import { useRoom } from "../useRoom";

function Tile({ stream, name, muted, note }: { stream: MediaStream | null; name: string; muted?: boolean; note?: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => { if (ref.current && ref.current.srcObject !== stream) ref.current.srcObject = stream; }, [stream]);
  return (
    <div className="relative aspect-video overflow-hidden rounded-xl bg-slate-900" data-testid="tile">
      <video ref={ref} autoPlay playsInline muted={muted} className="h-full w-full object-cover" />
      {!stream && <div className="absolute inset-0 grid place-items-center text-sm text-slate-300">{note ?? "Connecting…"}</div>}
      <span className="absolute bottom-2 left-2 rounded bg-black/60 px-2 py-0.5 text-xs text-white">{name}</span>
    </div>
  );
}

const time = (s: string) => new Date(s).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

/** The meeting: everyone's picture, your own controls and the written chat beside it. */
export function MeetingRoom({ info, onLeave, onEnd }: { info: RoomInfo; onLeave: (why: "left" | "ended" | "removed") => void; onEnd?: () => void }) {
  const room = useRoom(info, (why) => onLeave(why));
  const [text, setText] = useState("");
  const log = useRef<HTMLDivElement>(null);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }); }, [room.chat.length]);
  const others = room.participants.filter((p) => p.peer !== info.me.peer);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const t = text.trim();
    if (!t) return;
    setText("");
    try { await room.say(t); } catch { toast.error("The message was not sent."); setText(t); }
  }
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_20rem]" data-testid="meeting-room">
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2"><h2 className="text-lg font-semibold">{info.meeting.title}</h2><span className="text-sm text-muted-foreground">{room.participants.filter((p) => p.present).length} here</span></div>
        {room.media === "none" && <p className="rounded-md border border-amber-500/40 bg-amber-500/10 p-2 text-sm">Your camera and microphone could not be opened. You can still see, hear and type. Allow them in the browser's address bar if you want to be heard.</p>}
        {room.media === "audio" && <p className="rounded-md border p-2 text-sm text-muted-foreground">No camera found: you are joining with sound only.</p>}
        <div className="grid gap-3 sm:grid-cols-2" data-testid="tiles">
          <Tile stream={room.local} name={`${info.me.name} (you)`} muted note={room.cam ? "Starting camera…" : "Camera off"} />
          {others.map((p) => <Tile key={p.peer} stream={room.remotes[p.peer]?.stream ?? null} name={p.name} note={p.present ? "Connecting…" : "Not here yet"} />)}
        </div>
        <div className="flex flex-wrap justify-center gap-2" data-testid="controls">
          <Button variant={room.mic ? "outline" : "destructive"} onClick={room.toggleMic} aria-label={room.mic ? "Mute" : "Unmute"} aria-pressed={!room.mic}>{room.mic ? <Mic className="h-4 w-4" /> : <MicOff className="h-4 w-4" />}</Button>
          <Button variant={room.cam ? "outline" : "destructive"} onClick={room.toggleCam} disabled={room.media !== "ok"} aria-label={room.cam ? "Camera off" : "Camera on"}>{room.cam ? <Video className="h-4 w-4" /> : <VideoOff className="h-4 w-4" />}</Button>
          <Button variant={room.sharing ? "default" : "outline"} onClick={room.toggleShare} disabled={room.media !== "ok"} aria-label="Share screen"><MonitorUp className="mr-2 h-4 w-4" />{room.sharing ? "Stop sharing" : "Share screen"}</Button>
          <Button variant="outline" onClick={() => onLeave("left")} data-testid="leave"><PhoneOff className="mr-2 h-4 w-4" />Leave</Button>
          {onEnd && <Button variant="destructive" onClick={onEnd} data-testid="end-meeting">End for everyone</Button>}
        </div>
      </div>
      <div className="flex h-[28rem] flex-col rounded-xl border lg:h-auto lg:min-h-[24rem]">
        <p className="border-b px-3 py-2 text-sm font-medium">Messages</p>
        <div ref={log} className="flex-1 space-y-2 overflow-y-auto p-3 text-sm" data-testid="meeting-chat">
          {room.chat.length === 0 && <p className="text-muted-foreground">Nothing written yet.</p>}
          {room.chat.map((c) => (
            <div key={c.id} className={c.peer === info.me.peer ? "text-right" : ""}><p className="text-xs text-muted-foreground">{c.peer === info.me.peer ? "You" : c.name} · {time(c.at)}</p><p className="inline-block max-w-full whitespace-pre-wrap break-words rounded-lg bg-muted px-2.5 py-1.5 text-left">{c.text}</p></div>))}
        </div>
        <form onSubmit={submit} className="flex gap-2 border-t p-2"><Input aria-label="Message" placeholder="Write to everyone" value={text} maxLength={1000} onChange={(e) => setText(e.target.value)} /><Button type="submit" size="icon" aria-label="Send"><Send className="h-4 w-4" /></Button></form>
      </div>
    </div>
  );
}
