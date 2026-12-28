import { create } from "zustand";

export interface DraftLine { product_id: string; name: string; unit: string; qty: string; cost: string }
export interface PurchaseDraft { supplierId: string; supplierName: string; lines: DraftLine[] }

/** A purchase prepared elsewhere (the reorder list) and waiting for the New purchase form to pick it up. Lives in memory only. */
interface State { draft: PurchaseDraft | null; set: (d: PurchaseDraft) => void; take: () => PurchaseDraft | null }
export const usePurchaseDraft = create<State>((set, get) => ({
  draft: null,
  set: (draft) => set({ draft }),
  take: () => { const d = get().draft; if (d) set({ draft: null }); return d; },
}));
