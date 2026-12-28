import { create } from "zustand";
import type { BillSnapshot } from "./pos.store";

export interface HeldBill { id: string; at: number; label: string; items: number; snap: BillSnapshot }

const KEY = "dsp.pos.held";
const MAX = 20;

function read(): HeldBill[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(raw) ? raw.filter((h) => h && h.id && h.snap && Array.isArray(h.snap.lines)).slice(0, MAX) : [];
  } catch { return []; }
}
function write(list: HeldBill[]) {
  try { localStorage.setItem(KEY, JSON.stringify(list)); } catch { /* storage blocked: held bills last until the page reloads */ }
}

interface HeldState {
  bills: HeldBill[];
  loaded: boolean;
  init: () => void;
  hold: (snap: BillSnapshot) => boolean;          // false when the shelf is full
  take: (id: string) => HeldBill | undefined;     // remove and return one
}

/** Bills put aside on this device while the cashier serves someone else. They survive a reload. */
export const useHeld = create<HeldState>((set, get) => ({
  bills: [], loaded: false,
  init: () => { if (!get().loaded) set({ bills: read(), loaded: true }); },
  hold: (snap) => {
    if (get().bills.length >= MAX) return false;
    const n = get().bills.length + 1;
    const item: HeldBill = { id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, at: Date.now(), label: snap.customer?.name || `Bill ${n}`, items: snap.lines.length, snap };
    const bills = [item, ...get().bills];
    write(bills); set({ bills });
    return true;
  },
  take: (id) => {
    const found = get().bills.find((b) => b.id === id);
    const bills = get().bills.filter((b) => b.id !== id);
    write(bills); set({ bills });
    return found;
  },
}));
