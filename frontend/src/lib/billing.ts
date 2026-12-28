// The ONE place bill maths lives, so the billing screen, invoices, printing and the ledger agree.
// Money is in paise and quantities in milli-units (whole numbers). The backend sales module repeats these rules and its tests must match.
import { toPaise } from "./pricing";

export interface BillLine { priceP: number; qtyMilli: number; taxBp: number; inclusive: boolean }
export interface LineResult { gross: number; discount: number; tax: number; total: number }
export interface BillTotals { lines: LineResult[]; subtotal: number; discount: number; tax: number; total: number }
export type DiscountMode = "amount" | "percent";

export const lineGross = (priceP: number, qtyMilli: number) => Math.round((priceP * qtyMilli) / 1000);

/** What the typed discount comes to in paise, never more than the subtotal. Empty or invalid: 0. */
export function discountPaise(mode: DiscountMode, text: string, subtotal: number): number {
  let d = 0;
  if (mode === "amount") d = toPaise(text) ?? 0;
  else {
    const t = text.trim();
    const pct = /^\d+(\.\d{1,2})?$/.test(t) ? Number(t) : 0;
    d = Math.round((subtotal * Math.min(pct, 100)) / 100);
  }
  return Math.max(0, Math.min(d, subtotal));
}

/**
 * GST is worked out after the discounts. `offers` is what each line's offer takes off (same order as `lines`); the bill discount (a coupon or a typed one)
 * is then shared over the lines in proportion to what is left of their value. A line's discount is its offer plus its share.
 */
export function billTotals(lines: BillLine[], discount: number, offers?: number[]): BillTotals {
  const gross = lines.map((l) => lineGross(l.priceP, l.qtyMilli));
  const own = gross.map((g, i) => Math.min(Math.max(0, offers?.[i] ?? 0), g));
  const left = gross.map((g, i) => g - own[i]);
  const subtotal = gross.reduce((a, b) => a + b, 0);
  const pool = left.reduce((a, b) => a + b, 0);
  const d = Math.max(0, Math.min(discount, pool));
  let given = 0;
  const lastIdx = left.reduce((acc, g, i) => (g > 0 ? i : acc), -1);
  const results = lines.map((l, i): LineResult => {
    const share = pool === 0 ? 0 : i === lastIdx ? d - given : Math.floor((d * left[i]) / pool);
    given += share;
    const net = left[i] - share;
    if (l.inclusive) {
      const tax = net - Math.round((net * 10000) / (10000 + l.taxBp));
      return { gross: gross[i], discount: share + own[i], tax, total: net };
    }
    const tax = Math.round((net * l.taxBp) / 10000);
    return { gross: gross[i], discount: share + own[i], tax, total: net + tax };
  });
  return {
    lines: results, subtotal, discount: d + own.reduce((a, b) => a + b, 0),
    tax: results.reduce((a, r) => a + r.tax, 0),
    total: results.reduce((a, r) => a + r.total, 0),
  };
}

/** "2.5" -> 2500 for a unit with up to `decimals` decimals. Invalid, zero or too many decimals -> null. */
export function parseQtyMilli(text: string, decimals: number): number | null {
  const t = text.trim();
  if (!/^\d+(\.\d+)?$/.test(t)) return null;
  const [whole, frac = ""] = t.split(".");
  if (frac.length > decimals) return null;
  const milli = Number(whole) * 1000 + Number(frac.padEnd(3, "0").slice(0, 3));
  return milli > 0 ? milli : null;
}

export function formatQtyMilli(milli: number): string {
  const whole = Math.floor(milli / 1000);
  const frac = String(milli % 1000).padStart(3, "0").replace(/0+$/, "");
  return frac ? `${whole}.${frac}` : String(whole);
}
