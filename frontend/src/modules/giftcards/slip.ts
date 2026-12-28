import type { SlipItem } from "@/modules/printing/api";
import type { GiftCard } from "./api";

const rs = (p: number) => `Rs.${(p / 100).toFixed(2)}`;

/** A small slip to hand over with a gift card: the code, the value and the last day. */
export function giftCardSlip(c: GiftCard, shop: string): { title: string; items: SlipItem[] } {
  const items: SlipItem[] = [];
  if (shop) items.push({ text: shop, center: true });
  items.push({ text: c.show_code, center: true, bold: true }, { left: "Value", right: rs(c.balance_paise), bold: true });
  items.push({ left: "Valid until", right: c.expires_on ? new Date(c.expires_on + "T00:00:00").toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "no end date" });
  if (c.buyer_name) items.push({ left: "For", right: c.buyer_name.slice(0, 24) });
  items.push({ rule: true }, { text: "Show this code at the counter to pay with the card. Keep it safe: anyone with the code can spend it.", center: true });
  return { title: "GIFT CARD", items };
}
