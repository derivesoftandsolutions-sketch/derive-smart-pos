import { create } from "zustand";
import { parseLine, Stabilizer, type LineConfig } from "./logic";
import { SerialLink, serialSupported, type PortSettings } from "./serial";
import { SimScale } from "./simulator";
import { get as apiGet } from "@/lib/api";
import type { LiveLines, ScaleSettings } from "./api";

export type LinkStatus = "off" | "needs_port" | "connecting" | "connected" | "no_data" | "error" | "unsupported";
export interface RawLine { at: number; text: string; grams: number | null; stable: boolean | null }

interface ScaleState {
  status: LinkStatus;
  message: string;
  grams: number;               // the latest weight
  stable: boolean;             // is it steady
  seen: number;                // when the last weight arrived (ms)
  raw: RawLine[];              // the last few lines, for the Test screen
  simulating: boolean;
  start: (cfg: ScaleSettings) => Promise<void>;
  choosePort: (cfg: ScaleSettings) => Promise<void>;
  stop: () => Promise<void>;
  simAdd: (g: number) => void;
  simClear: () => void;
}

let link: SerialLink | null = null;
let sim: SimScale | null = null;
let stab: Stabilizer | null = null;
let watchdog: ReturnType<typeof setInterval> | null = null;
let cfgNow: ScaleSettings | null = null;
let poller: ReturnType<typeof setTimeout> | null = null;
let pollOn = false;

const lineCfg = (c: ScaleSettings): LineConfig => ({ profile: c.profile, unit: c.unit, pattern: c.pattern });
const portCfg = (c: ScaleSettings): PortSettings => ({ baud: c.baud, data_bits: c.data_bits, stop_bits: c.stop_bits, parity: c.parity, flow: c.flow, poll_command: c.poll_command, poll_ms: c.poll_ms });

export const useScale = create<ScaleState>((set, get) => {
  function onLine(text: string) {
    const c = cfgNow;
    if (!c || !stab) return;
    const p = parseLine(text, lineCfg(c));
    const now = Date.now();
    const entry: RawLine = { at: now, text, grams: p?.grams ?? null, stable: p?.stable ?? null };
    if (!p) return set((s) => ({ raw: [entry, ...s.raw].slice(0, 12) }));
    const r = stab.push(Math.max(0, p.grams), p.stable, now);
    set((s) => ({ grams: r.grams, stable: r.stable, seen: now, status: s.status === "no_data" || s.status === "connecting" ? "connected" : s.status, message: "", raw: [entry, ...s.raw].slice(0, 12) }));
  }
  function watch() {
    if (watchdog) clearInterval(watchdog);
    watchdog = setInterval(() => {
      const s = get();
      if ((s.status === "connected") && Date.now() - s.seen > 4000) set({ status: "no_data", message: "No weight is coming from the scale. Check the cable, the baud rate and the scale type." });
    }, 1000);
  }
  /** A tablet or phone: the helper program on the scale's PC sends lines to the server; pick up the new ones. */
  async function poll(after: number) {
    if (!pollOn) return;
    let next = after;
    try {
      const r = await apiGet<LiveLines>(`/scales/live/?after=${after}`);
      if (!pollOn) return;
      const alive = r.age_ms !== null && r.age_ms <= 5000;
      if (r.seq < after) next = 0;                                   // the server was reset: start again
      else { if (alive) for (const l of r.lines) onLine(l.text); next = r.seq; }   // old lines from a helper that has stopped are not a weight
      if (!alive) set({ status: "no_data", message: "The scale helper on the scale's PC is not sending. Is it running?", seen: 0 });
      else set((s) => (s.status === "connected" ? { message: "" } : { status: "connected", message: "", seen: Date.now() }));
    } catch {
      if (pollOn) set({ status: "error", message: "Cannot reach the POS server." });
    }
    if (pollOn) poller = setTimeout(() => void poll(next), 300);
  }
  async function connectPort(c: ScaleSettings, port: Awaited<ReturnType<typeof SerialLink.choose>>) {
    link = new SerialLink(portCfg(c), { onLine, onClosed: (m) => set({ status: "error", message: m }) });
    set({ status: "connecting", message: "" });
    try { await link.open(port); set({ status: "connected", seen: Date.now() }); watch(); }
    catch (e) { link = null; set({ status: "error", message: e instanceof Error ? e.message : "Could not open the port. Is another program using it?" }); }
  }
  return {
    status: "off", message: "", grams: 0, stable: false, seen: 0, raw: [], simulating: false,
    async start(c) {
      await get().stop();
      cfgNow = c; stab = new Stabilizer({ stable_ms: c.stable_ms, noise_g: c.noise_g });
      if (c.connection === "helper") {
        pollOn = true; set({ status: "connecting", message: "" }); void poll(0); return;
      }
      if (c.connection === "simulator") {
        sim = new SimScale(onLine); sim.start(); set({ status: "connected", simulating: true, seen: Date.now(), grams: 0, stable: true }); watch(); return;
      }
      if (!serialSupported()) return set({ status: "unsupported", message: "This browser cannot read a scale. Use Chrome or Edge on the billing computer." });
      const port = await SerialLink.remembered();
      if (!port) return set({ status: "needs_port", message: "Press Connect scale and choose the scale's COM port." });
      await connectPort(c, port);
    },
    async choosePort(c) {
      try { cfgNow = c; stab = new Stabilizer({ stable_ms: c.stable_ms, noise_g: c.noise_g }); await link?.close(); await connectPort(c, await SerialLink.choose()); }
      catch (e) { if (!(e instanceof DOMException && e.name === "NotFoundError")) set({ status: "error", message: e instanceof Error ? e.message : "Could not choose a port." }); }
    },
    async stop() {
      if (watchdog) clearInterval(watchdog);
      pollOn = false; if (poller) clearTimeout(poller); poller = null;
      watchdog = null; sim?.stop(); sim = null;
      await link?.close(); link = null;
      set({ status: "off", message: "", simulating: false, grams: 0, stable: false });
    },
    simAdd: (g) => sim?.add(g),
    simClear: () => sim?.clear(),
  };
});
