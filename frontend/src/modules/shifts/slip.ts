import type { SlipItem } from "@/modules/printing/api";
import type { Shift } from "./types";

// The printer shows plain letters only, so the rupee sign is written "Rs."
const rs = (p: number) => `Rs.${(p / 100).toFixed(2)}`;
const stamp = (s: string) => new Date(s).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "numeric", minute: "2-digit" });

/** The lines of a shift slip: who, when, how the drawer's expected cash is made up, what was counted and the result, and what was paid some other way. */
export function shiftSlip(s: Shift, shop: string, printedAt: Date = new Date()): { title: string; items: SlipItem[] } {
  const f = s.figures;
  const items: SlipItem[] = [];
  if (shop) items.push({ text: shop, center: true });
  items.push({ left: "Cashier", right: s.user_name.slice(0, 24) }, { left: "Opened", right: stamp(s.opened_at) });
  if (s.closed_at) items.push({ left: "Closed", right: stamp(s.closed_at) });
  if (f) items.push({ left: "Bills", right: `${f.bills}  (${rs(f.bills_total_paise)})` });
  items.push({ rule: true }, { text: "IN THE DRAWER", bold: true }, { left: "Float at the start", right: rs(s.opening_paise) });
  if (f) {
    items.push({ left: "Cash from sales", right: rs(f.sales.cash) });
    if (f.payments.cash) items.push({ left: "Udhaar paid in cash", right: rs(f.payments.cash) });
    if (f.gift_sold?.cash) items.push({ left: "Gift cards sold (cash)", right: rs(f.gift_sold.cash) });
    if (f.moves_in_paise) items.push({ left: "Cash put in", right: rs(f.moves_in_paise) });
    if (f.cancelled.cash) items.push({ left: `Cancelled bills${f.cancelled_count ? ` (${f.cancelled_count})` : ""}`, right: `-${rs(f.cancelled.cash)}` });
    if (f.refunds.cash) items.push({ left: `Cash refunds${f.returns ? ` (${f.returns})` : ""}`, right: `-${rs(f.refunds.cash)}` });
    if (f.gift_refunded?.cash) items.push({ left: "Gift card money returned", right: `-${rs(f.gift_refunded.cash)}` });
    if (f.moves_out_paise) items.push({ left: "Cash taken out", right: `-${rs(f.moves_out_paise)}` });
  }
  items.push({ rule: true }, { left: "Should be in drawer", right: rs(s.expected_paise ?? f?.expected_paise ?? 0), bold: true });
  if (s.counted_paise !== null) {
    items.push({ left: "Counted", right: rs(s.counted_paise), bold: true });
    const d = s.difference_paise ?? 0;
    items.push({ text: s.verdict === "exact" ? "DRAWER IS EXACT" : s.verdict === "short" ? `SHORT BY ${rs(-d)}` : `OVER BY ${rs(d)}`, center: true, bold: true });
  }
  if (f) {
    const other: SlipItem[] = [];
    if (f.sales.upi) other.push({ left: "UPI", right: rs(f.sales.upi) });
    if (f.sales.card) other.push({ left: "Card", right: rs(f.sales.card) });
    if (f.udhaar_paise) other.push({ left: "On udhaar", right: rs(f.udhaar_paise) });
    if (f.wallet_paise) other.push({ left: "Store credit used", right: rs(f.wallet_paise) });
    if (f.gift_paise) other.push({ left: "Gift card used", right: rs(f.gift_paise) });
    if (other.length) items.push({ rule: true }, { text: "NOT IN THE DRAWER", bold: true }, ...other);
  }
  if (s.close_note) items.push({ rule: true }, { text: `Note: ${s.close_note}` });
  items.push({ rule: true }, { text: `Printed ${stamp(printedAt.toISOString())}`, center: true }, { text: "Cashier sign: ____________" }, { text: "Owner sign: ____________" });
  return { title: s.status === "open" ? "SHIFT SO FAR" : "SHIFT SLIP", items };
}
