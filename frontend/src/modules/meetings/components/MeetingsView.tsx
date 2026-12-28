"use client";
import { useState } from "react";
import { KeyRound, Lock, Video } from "lucide-react";
import { toast } from "sonner";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { type RoomInfo, enterRoom, joinWithCode, useEndMeeting, useMeetingSettings, useMyInvitations, useSaveMeetingSettings } from "../api";
import { HostPanel } from "./HostPanel";
import { MeetingRoom } from "./MeetingRoom";

function GuestPanel({ onRoom }: { onRoom: (r: RoomInfo) => void }) {
  const mine = useMyInvitations(true);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  async function go(c: string) {
    setBusy(true);
    try { onRoom(await joinWithCode(c)); } catch (e) { toast.error(e instanceof ApiError ? e.message : "Could not join."); } finally { setBusy(false); }
  }
  return (
    <div className="max-w-xl space-y-4">
      <Card><CardHeader><CardTitle className="text-base">Join a meeting</CardTitle><CardDescription>Type the code you were sent in your messages. It is yours alone: it will not open for anyone else.</CardDescription></CardHeader>
        <CardContent><form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void go(code); }}>
          <div className="flex-1 space-y-1.5"><Label htmlFor="mcode" className="sr-only">Join code</Label><Input id="mcode" className="font-mono uppercase tracking-widest" placeholder="XXXX-XXXX-XXXX" value={code} onChange={(e) => setCode(e.target.value)} autoComplete="off" /></div>
          <LoadingButton type="submit" isLoading={busy} disabled={code.trim().length < 12}><KeyRound className="mr-2 h-4 w-4" />Join</LoadingButton></form></CardContent></Card>
      {mine.data && mine.data.length > 0 && (
        <Card data-testid="my-invitations"><CardHeader><CardTitle className="text-base">Waiting for you</CardTitle></CardHeader>
          <CardContent className="space-y-2">{mine.data.map((i) => (
            <div key={i.meeting_id} className="flex items-center gap-3 rounded-md border p-2 text-sm"><Video className="h-4 w-4 text-indigo-600" /><span className="flex-1">{i.title}<span className="block text-xs text-muted-foreground">from {i.host_name}</span></span>
              <Button size="sm" disabled={busy} onClick={() => void go(i.code)} data-testid="join-invitation">Join now</Button></div>))}</CardContent></Card>)}
    </div>
  );
}

/** Meetings: the admin starts one and gives each manager a personal code; a manager types it (or presses Join) and comes in. */
export function MeetingsView() {
  const can = useAuth((s) => s.can);
  const isHost = can("meetings.host");
  const settings = useMeetingSettings();
  const save = useSaveMeetingSettings();
  const end = useEndMeeting();
  const [room, setRoom] = useState<{ info: RoomInfo } | null>(null);
  const s = settings.data;

  async function openRoom(id: string) {
    try { setRoom({ info: await enterRoom(id) }); } catch (e) { toast.error(e instanceof ApiError ? e.message : "Could not open the room."); }
  }
  if (!s) return <Skeleton className="h-64 w-full max-w-2xl" />;
  if (!s.allowed) return <Card className="max-w-xl"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Meetings are not included in your plan.</p></CardContent></Card>;
  if (room) {
    const leave = (why: "left" | "ended" | "removed") => { setRoom(null); if (why === "ended") toast.message("The meeting has ended."); if (why === "removed") toast.error("You were taken out of this meeting."); };
    return <MeetingRoom info={room.info} onLeave={leave} onEnd={room.info.me.host ? () => end.mutate(room.info.meeting.id, { onSuccess: () => leave("left") }) : undefined} />;
  }
  return (
    <div className="space-y-4" data-testid="meetings">
      {isHost && (
        <Card className="max-w-2xl"><CardContent className="flex items-center justify-between gap-3 pt-6">
          <div><Label htmlFor="meton">Online meetings</Label><p className="text-xs text-muted-foreground">Off by default. Video runs between the browsers; nothing is recorded or kept except the written messages.</p></div>
          <Switch id="meton" checked={s.enabled} disabled={save.isPending} onCheckedChange={(on) => save.mutate(on)} /></CardContent></Card>)}
      {!s.enabled ? <p className="text-sm text-muted-foreground">{isHost ? "Switch meetings on to start one." : "Meetings are not switched on."}</p>
        : isHost ? <HostPanel onOpen={(id) => void openRoom(id)} /> : <GuestPanel onRoom={(info) => setRoom({ info })} />}
    </div>
  );
}
