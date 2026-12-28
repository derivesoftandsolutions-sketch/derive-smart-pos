"use client";
import { useState } from "react";
import { Copy, DoorOpen, Plus, ShieldX, Video } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { type Meeting, useCreateMeeting, useEndMeeting, useInvitePerson, useMeetings, usePeople, useRevokeInvite } from "../api";

const when = (s: string) => new Date(s).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "numeric", minute: "2-digit" });
const copy = (t: string) => navigator.clipboard?.writeText(t).then(() => toast.success("Code copied"), () => toast.error("Could not copy"));

function NewMeeting({ onStarted }: { onStarted: (m: Meeting) => void }) {
  const people = usePeople(true);
  const create = useCreateMeeting();
  const [title, setTitle] = useState("");
  const [picked, setPicked] = useState<Record<string, string>>({});     // user id -> label
  const ids = Object.keys(picked);
  const toggle = (id: string, name: string, on: boolean) => setPicked((p) => { const n = { ...p }; if (on) n[id] = name.replace(/^manager\s+/i, ""); else delete n[id]; return n; });
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      const r = await create.mutateAsync({ title, invitees: ids.map((id) => ({ user_id: id, label: picked[id] })) });
      setTitle(""); setPicked({}); toast.success("Meeting created. Each manager has their own code in their messages."); onStarted(r.meeting);
    } catch { /* the error toast was shown by the hook */ }
  }
  return (
    <Card className="max-w-2xl"><CardHeader><CardTitle className="text-base">New meeting</CardTitle><CardDescription>Choose the managers. Each gets a code of their own in their message window; it opens the meeting only for them.</CardDescription></CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-4" data-testid="new-meeting">
          <div className="space-y-2"><Label htmlFor="mtitle">Meeting name</Label><Input id="mtitle" maxLength={80} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Weekly review" /></div>
          <div className="space-y-2"><Label>Managers to invite</Label>
            {people.data?.length === 0 && <p className="text-sm text-muted-foreground">No managers yet. Add them on the People page.</p>}
            {people.data?.map((p) => (
              <div key={p.id} className="flex items-center gap-3 rounded-md border p-2" data-testid="person-row">
                <Checkbox checked={p.id in picked} onCheckedChange={(v) => toggle(p.id, p.name, v === true)} aria-label={`Invite ${p.name}`} />
                <span className="min-w-0 flex-1 truncate text-sm">{p.name}<span className="ml-2 text-xs text-muted-foreground">{p.email}</span></span>
                {p.id in picked && <Input className="h-8 w-36" aria-label={`Name shown for ${p.name}`} placeholder="Shown as" maxLength={40} value={picked[p.id]} onChange={(e) => setPicked((s) => ({ ...s, [p.id]: e.target.value }))} />}
              </div>))}
          </div>
          <LoadingButton type="submit" isLoading={create.isPending} disabled={title.trim().length < 2 || ids.length === 0}><Plus className="mr-2 h-4 w-4" />Create and send codes</LoadingButton>
        </form>
      </CardContent></Card>
  );
}

function MeetingCard({ m, onOpen }: { m: Meeting; onOpen: (id: string) => void }) {
  const end = useEndMeeting(), revoke = useRevokeInvite(), invite = useInvitePerson();
  const live = m.status === "live";
  return (
    <Card data-testid="meeting-card"><CardHeader className="flex-row items-start justify-between gap-2"><div><CardTitle className="text-base">{m.title}</CardTitle><CardDescription>{when(m.created_at)} · {live ? "On now" : "Ended"}</CardDescription></div>
      {live ? <div className="flex gap-2"><Button size="sm" onClick={() => onOpen(m.id)} data-testid="open-room"><DoorOpen className="mr-2 h-4 w-4" />Open room</Button><LoadingButton size="sm" variant="outline" isLoading={end.isPending} onClick={() => end.mutate(m.id)}>End</LoadingButton></div> : <Badge variant="secondary">Ended</Badge>}</CardHeader>
      <CardContent className="space-y-2">
        {m.invites.map((i) => (
          <div key={i.id} className="flex flex-wrap items-center gap-2 rounded-md border p-2 text-sm" data-testid="invite-row">
            <span className="min-w-0 flex-1 truncate font-medium">{i.name}<span className="ml-2 text-xs font-normal text-muted-foreground">{i.user_name}</span></span>
            {i.status === "revoked" ? <Badge variant="secondary">Code cancelled</Badge> : <>
              <Badge variant={i.present ? "default" : "secondary"}>{i.present ? "In the room" : i.joined ? "Left" : "Not joined"}</Badge>
              {live && i.code && <><span className="font-mono tracking-wider" data-testid="invite-code">{i.code}</span>
                <Button size="icon" variant="ghost" aria-label={`Copy code for ${i.name}`} onClick={() => copy(i.code!)}><Copy className="h-4 w-4" /></Button>
                <Button size="icon" variant="ghost" aria-label={`Cancel code of ${i.name}`} title="Cancel this code and send them out" onClick={() => revoke.mutate({ id: m.id, invite: i.id })}><ShieldX className="h-4 w-4" /></Button>
                <Button size="sm" variant="outline" onClick={() => invite.mutate({ id: m.id, user_id: i.user_id, label: i.name }, { onSuccess: () => toast.success("A new code was sent") })}>New code</Button></>}
            </>}
          </div>))}
      </CardContent></Card>
  );
}

/** The admin's side: switch meetings on, start one for chosen managers, see who is in, and open the room. */
export function HostPanel({ onOpen }: { onOpen: (id: string) => void }) {
  const list = useMeetings(true);
  return (
    <div className="space-y-4">
      <NewMeeting onStarted={(m) => onOpen(m.id)} />
      <h2 className="flex items-center gap-2 text-sm font-medium text-muted-foreground"><Video className="h-4 w-4" />Recent meetings</h2>
      {list.data?.length === 0 && <p className="text-sm text-muted-foreground">No meetings yet.</p>}
      <div className="grid gap-4 xl:grid-cols-2">{list.data?.map((m) => <MeetingCard key={m.id} m={m} onOpen={onOpen} />)}</div>
    </div>
  );
}
