"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { type ChatLine, type Participant, type RoomInfo, pollRoom, sendChat, sendSignal } from "./api";

export interface Remote { peer: string; name: string; stream: MediaStream | null; state: string }
const POLL_MS = 1000;

/** The meeting room, the browser's side. Everyone connects straight to everyone else (peer to peer); the server only passes the short setup notes and the chat. */
export function useRoom(info: RoomInfo, onEnded: (why: "ended" | "removed") => void) {
  const id = info.meeting.id;
  const me = info.me.peer;
  const [participants, setParticipants] = useState<Participant[]>([]);
  const [remotes, setRemotes] = useState<Record<string, Remote>>({});
  const [chat, setChat] = useState<ChatLine[]>([]);
  const [local, setLocal] = useState<MediaStream | null>(null);
  const [mic, setMic] = useState(true);
  const [cam, setCam] = useState(true);
  const [sharing, setSharing] = useState(false);
  const [media, setMedia] = useState<"starting" | "ok" | "audio" | "none">("starting");
  const pcs = useRef<Map<string, RTCPeerConnection>>(new Map());
  const pending = useRef<Map<string, RTCIceCandidateInit[]>>(new Map());
  const stream = useRef<MediaStream | null>(null);
  const camTrack = useRef<MediaStreamTrack | null>(null);
  const screen = useRef<MediaStream | null>(null);
  const cursor = useRef({ signal: 0, chat: 0 });
  const names = useRef<Record<string, string>>({});
  const ended = useRef(onEnded);
  ended.current = onEnded;

  const setRemote = useCallback((peer: string, patch: Partial<Remote>) => setRemotes((r) => ({ ...r, [peer]: { peer, name: names.current[peer] ?? peer, stream: null, state: "connecting", ...(r[peer] as Partial<Remote> | undefined), ...patch } })), []);
  const drop = useCallback((peer: string) => {
    pcs.current.get(peer)?.close(); pcs.current.delete(peer); pending.current.delete(peer);
    setRemotes((r) => { const n = { ...r }; delete n[peer]; return n; });
  }, []);

  const connect = useCallback((peer: string): RTCPeerConnection => {
    const pc = new RTCPeerConnection({ iceServers: info.ice_servers });
    pcs.current.set(peer, pc);
    stream.current?.getTracks().forEach((t) => pc.addTrack(t, stream.current!));
    pc.onicecandidate = (e) => { if (e.candidate) void sendSignal(id, peer, "ice", e.candidate.toJSON()).catch(() => undefined); };
    pc.ontrack = (e) => setRemote(peer, { stream: e.streams[0] ?? new MediaStream([e.track]) });
    pc.onconnectionstatechange = () => {
      setRemote(peer, { state: pc.connectionState });
      if (pc.connectionState === "failed" || pc.connectionState === "closed") { if (pcs.current.get(peer) === pc) drop(peer); }
    };
    return pc;
  }, [id, info.ice_servers, setRemote, drop]);

  const flush = async (peer: string, pc: RTCPeerConnection) => {
    for (const c of pending.current.get(peer) ?? []) await pc.addIceCandidate(c).catch(() => undefined);
    pending.current.delete(peer);
  };

  // our own camera and microphone
  useEffect(() => {
    let dead = false;
    (async () => {
      let s: MediaStream | null = null, mode: "ok" | "audio" | "none" = "ok";
      try { s = await navigator.mediaDevices.getUserMedia({ audio: true, video: { width: { ideal: 640 }, height: { ideal: 360 } } }); }
      catch {
        try { s = await navigator.mediaDevices.getUserMedia({ audio: true }); mode = "audio"; } catch { mode = "none"; }
      }
      if (dead) { s?.getTracks().forEach((t) => t.stop()); return; }
      stream.current = s; camTrack.current = s?.getVideoTracks()[0] ?? null; setLocal(s); setMedia(mode); if (mode !== "ok") setCam(false); if (mode === "none") setMic(false);
    })();
    return () => { dead = true; };
  }, []);

  // the loop: ask the server what is new, answer it, and start calls to people who are here
  useEffect(() => {
    if (media === "starting") return;
    let stop = false;
    const tick = async () => {
      let p;
      try { p = await pollRoom(id, cursor.current.signal, cursor.current.chat); } catch { return; }
      if (stop) return;
      if (p.status !== "live") { ended.current(p.status === "removed" ? "removed" : "ended"); return; }
      names.current = Object.fromEntries(p.participants.map((x) => [x.peer, x.name]));
      setParticipants(p.participants);
      if (p.chat.length) { cursor.current.chat = p.chat[p.chat.length - 1].id; setChat((c) => [...c, ...p.chat]); }
      for (const s of p.signals) {
        cursor.current.signal = Math.max(cursor.current.signal, s.id);
        try {
          if (s.kind === "offer") {
            drop(s.from);
            const pc = connect(s.from); setRemote(s.from, {});
            await pc.setRemoteDescription(s.data as RTCSessionDescriptionInit);
            await flush(s.from, pc);
            await pc.setLocalDescription(await pc.createAnswer());
            await sendSignal(id, s.from, "answer", pc.localDescription!.toJSON());
          } else if (s.kind === "answer") {
            const pc = pcs.current.get(s.from);
            if (pc && pc.signalingState === "have-local-offer") { await pc.setRemoteDescription(s.data as RTCSessionDescriptionInit); await flush(s.from, pc); }
          } else if (s.kind === "ice") {
            const pc = pcs.current.get(s.from);
            if (pc && pc.remoteDescription) await pc.addIceCandidate(s.data as RTCIceCandidateInit).catch(() => undefined);
            else pending.current.set(s.from, [...(pending.current.get(s.from) ?? []), s.data as RTCIceCandidateInit]);
          } else if (s.kind === "bye") drop(s.from);
        } catch { /* a bad note from one person must not stop the rest */ }
      }
      for (const x of p.participants) {          // the lower id starts the call, so two people never both start one
        if (x.peer === me) continue;
        if (!x.present) { if (pcs.current.has(x.peer)) drop(x.peer); continue; }
        if (pcs.current.has(x.peer) || me > x.peer) continue;
        const pc = connect(x.peer); setRemote(x.peer, {});
        try { await pc.setLocalDescription(await pc.createOffer()); await sendSignal(id, x.peer, "offer", pc.localDescription!.toJSON()); } catch { drop(x.peer); }
      }
    };
    const t = setInterval(() => void tick(), POLL_MS);
    void tick();
    return () => { stop = true; clearInterval(t); };
  }, [media, id, me, connect, drop, setRemote]);

  // leaving: tell the others, let go of the camera
  useEffect(() => () => {
    for (const peer of pcs.current.keys()) void sendSignal(id, peer, "bye", {}).catch(() => undefined);
    pcs.current.forEach((pc) => pc.close()); pcs.current.clear();
    stream.current?.getTracks().forEach((t) => t.stop()); screen.current?.getTracks().forEach((t) => t.stop());
  }, [id]);

  const toggleMic = () => { const t = stream.current?.getAudioTracks()[0]; if (!t) return; t.enabled = !t.enabled; setMic(t.enabled); };
  const toggleCam = () => { const t = camTrack.current; if (!t) return; t.enabled = !t.enabled; setCam(t.enabled); };
  const swapVideo = async (track: MediaStreamTrack | null) => {
    for (const pc of pcs.current.values()) for (const s of pc.getSenders()) if (s.track?.kind === "video") await s.replaceTrack(track).catch(() => undefined);
  };
  const toggleShare = async () => {
    if (sharing) { screen.current?.getTracks().forEach((t) => t.stop()); screen.current = null; await swapVideo(camTrack.current); setSharing(false); return; }
    try {
      const s = await navigator.mediaDevices.getDisplayMedia({ video: true });
      screen.current = s; const t = s.getVideoTracks()[0];
      t.onended = () => { screen.current = null; void swapVideo(camTrack.current); setSharing(false); };
      await swapVideo(t); setSharing(true);
    } catch { /* the person cancelled the picker */ }
  };
  const say = (text: string) => sendChat(id, text);

  return { participants, remotes, chat, local, mic, cam, sharing, media, toggleMic, toggleCam, toggleShare, say };
}
