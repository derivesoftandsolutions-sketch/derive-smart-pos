import type { Invoice } from "./types";

/** The coupon or typed discount on a bill: the total discount less the offers and less what loyalty points paid. */
export const typedDiscountPaise = (i: Invoice): number => i.discount_paise - i.offer_discount_paise - (i.loyalty?.discount_paise ?? 0);

/** "Points earned 15 · balance 115", or "" when the bill has no points. */
export function pointsSentence(i: Invoice): string {
  const l = i.loyalty;
  if (!l || (!l.earned && !l.redeemed)) return "";
  return [l.earned ? `Points earned ${l.earned}` : "", l.balance !== undefined ? `balance ${l.balance}` : ""].filter(Boolean).join(" · ");
}
