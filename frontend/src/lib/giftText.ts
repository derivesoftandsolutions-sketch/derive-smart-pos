import { rupees } from "@/lib/utils";

export interface GiftLike { name: string; qty: number; trigger?: "qty" | "spend"; min_bill_paise?: number; worth_paise?: number }

/** The sentence printed on the bill: "For a purchase of ₹1,500 you won: Steel plate (worth ₹600)". */
export function giftSentence(g: GiftLike): string {
  const worth = g.worth_paise ? ` (worth ${rupees(g.worth_paise)}${g.qty > 1 ? " each" : ""})` : "";
  const qty = g.qty > 1 ? `${g.qty} × ` : "";
  if (g.trigger === "spend" && g.min_bill_paise) return `For a purchase of ${rupees(g.min_bill_paise)} you won: ${qty}${g.name}${worth}`;
  return `Free gift: ${qty}${g.name}${worth}`;
}
