import { create } from "zustand";
import type { DiscountMode } from "@/lib/billing";
import type { Product } from "@/types";
import type { Customer } from "@/modules/customers/api";
import { gramsFromQty } from "@/modules/scales/logic";

export interface CartLine { product: Product; qtyMilli: number; scaleG?: number }   // scaleG: grams of this line that were given to it from the weighing scale
export type PayMethod = "cash" | "upi" | "card" | "credit" | "wallet";   // a gift card or a part paid from store credit is set apart: walletUse, giftCode, giftUse
export type BillSnapshot = Pick<PosState, "lines" | "discountMode" | "discountText" | "pay" | "cashGiven" | "customer" | "paidNow" | "coupon" | "redeemPoints" | "walletUse" | "giftCode" | "giftUse">;
export type BrowseView = "list" | "grid";

interface PosState {
  lines: CartLine[];
  discountMode: DiscountMode;
  discountText: string;
  pay: PayMethod;
  cashGiven: string;
  customer: Customer | null;   // who an udhaar (credit) bill is for
  paidNow: string;             // what the customer pays now on an udhaar bill
  coupon: string;              // the coupon code on this bill ("" = none)
  redeemPoints: string;        // loyalty points the customer uses on this bill ("" = none)
  walletUse: string;           // store credit (rupees) paying a part of this bill ("" = none)
  giftCode: string;            // a gift card that pays a part ("" = none)
  giftUse: string;             // how much of it (rupees); "" = as much as the bill needs
  giftBalance: number;         // what is left on the checked card, in paise (0 = no checked card); not kept when a bill is held
  view: BrowseView;
  add: (p: Product, qtyMilli: number) => void;
  addScale: (p: Product, qtyMilli: number, grams: number) => void;   // an item weighed on the scale
  setQty: (id: string, qtyMilli: number) => void;
  remove: (id: string) => void;
  setDiscount: (mode: DiscountMode, text: string) => void;
  setPay: (m: PayMethod) => void;
  setCash: (t: string) => void;
  setCustomer: (c: Customer | null) => void;
  setPaidNow: (t: string) => void;
  setCoupon: (t: string) => void;
  setRedeemPoints: (t: string) => void;
  setPrepaid: (p: Partial<Pick<PosState, "walletUse" | "giftCode" | "giftUse" | "giftBalance">>) => void;
  setView: (v: BrowseView) => void;
  newBill: () => void;
  load: (snap: BillSnapshot) => void;      // bring a held bill back
}

const VIEW_KEY = "dsp.pos.view";
const savedView = (): BrowseView => {
  try { return localStorage.getItem(VIEW_KEY) === "grid" ? "grid" : "list"; } catch { return "list"; }
};

export const usePos = create<PosState>((set) => ({
  lines: [], discountMode: "amount", discountText: "", pay: "cash", cashGiven: "", customer: null, paidNow: "", coupon: "", redeemPoints: "", walletUse: "", giftCode: "", giftUse: "", giftBalance: 0, view: "list",
  add: (product, qtyMilli) => set((s) => {
    const found = s.lines.find((l) => l.product.id === product.id);
    if (found) return { lines: s.lines.map((l) => (l === found ? { product, qtyMilli: l.qtyMilli + qtyMilli } : l)) };
    return { lines: [...s.lines, { product, qtyMilli }] };
  }),
  addScale: (product, qtyMilli, grams) => set((s) => {
    const found = s.lines.find((l) => l.product.id === product.id);
    if (found) return { lines: s.lines.map((l) => (l === found ? { ...l, product, qtyMilli: l.qtyMilli + qtyMilli, scaleG: (l.scaleG ?? 0) + grams } : l)) };
    return { lines: [...s.lines, { product, qtyMilli, scaleG: grams }] };
  }),
  // a typed quantity can only shrink the weighed part: the weight the scale gave this line never exceeds what the line holds
  setQty: (id, qtyMilli) => set((s) => ({ lines: s.lines.map((l) => (l.product.id === id ? { ...l, qtyMilli, ...(l.scaleG ? { scaleG: Math.min(l.scaleG, gramsFromQty(l.product.unit, qtyMilli)) } : {}) } : l)) })),
  remove: (id) => set((s) => ({ lines: s.lines.filter((l) => l.product.id !== id) })),
  setDiscount: (discountMode, discountText) => set({ discountMode, discountText }),
  setPay: (pay) => set({ pay }),
  setCash: (cashGiven) => set({ cashGiven }),
  setCustomer: (customer) => set({ customer, redeemPoints: "", walletUse: "" }),
  setPaidNow: (paidNow) => set({ paidNow }),
  setCoupon: (coupon) => set({ coupon: coupon.trim().toUpperCase() }),
  setRedeemPoints: (redeemPoints) => set({ redeemPoints }),
  setPrepaid: (p) => set(p),
  setView: (view) => { try { localStorage.setItem(VIEW_KEY, view); } catch { /* storage blocked: the choice lasts until reload */ } set({ view }); },
  load: (snap) => set({ ...snap, redeemPoints: snap.redeemPoints ?? "", walletUse: snap.walletUse ?? "", giftCode: snap.giftCode ?? "", giftUse: snap.giftUse ?? "" }),     // a bill held before points existed has no redeemPoints
  newBill: () => set({ lines: [], discountText: "", pay: "cash", cashGiven: "", customer: null, paidNow: "", coupon: "", redeemPoints: "", walletUse: "", giftCode: "", giftUse: "", giftBalance: 0 }),
}));

/** Read the remembered list/picture choice once the page is on screen (not during server rendering). */
export const loadSavedView = () => usePos.setState({ view: savedView() });
