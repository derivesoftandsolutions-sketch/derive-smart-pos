// The ONE place price maths lives (margin, discount off MRP), so the product form, POS, ledger and dashboard agree.
// Money is in paise (whole numbers); percentages are rounded for display only.

/** "49.50" -> 4950. Empty or not a valid amount -> null. */
export function toPaise(text: string): number | null {
  const t = text.trim().replace(/,/g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return null;
  const [rupees, paise = ""] = t.split(".");
  return Number(rupees) * 100 + Number(paise.padEnd(2, "0"));
}

export interface PriceView {
  margin: number | null;      // paise earned per unit (selling - purchase)
  marginPct: number | null;   // margin as a share of the selling price
  discountPct: number;        // how far the selling price is below the MRP
  loss: boolean;              // selling below what it cost
  aboveMrp: boolean;          // selling above the printed MRP (not allowed)
}

export function priceView(price: number | null, cost: number | null, mrp: number | null): PriceView {
  const margin = price !== null && cost !== null ? price - cost : null;
  return {
    margin,
    marginPct: margin !== null && price ? Math.round((margin / price) * 1000) / 10 : null,
    discountPct: price !== null && mrp && mrp > price ? Math.round(((mrp - price) / mrp) * 1000) / 10 : 0,
    loss: margin !== null && margin < 0,
    aboveMrp: price !== null && mrp !== null && price > mrp,
  };
}
