/** Labels for packed goods. A pack is weighed once, a label is stuck on it, and the cashier later scans the label: the pack's weight comes with it.
 *  Two kinds of label:
 *   - EAN-13 barcode, the common "weighing scale" format: 20 + item code (5 digits) + weight in grams (5 digits) + check digit.
 *     The item code is the product's own 5-digit barcode, for example 00012. The label carries the weight, not the price, so the bill always uses today's rate.
 *   - QR code: "W|<product code>|<grams>". Works for any product code.
 *  Pure code, no browser. */

export const WEIGHT_PREFIX = "20";            // 20-29 are the codes shops may use for their own labels

export function ean13Check(d12: string): number {
  let sum = 0;
  for (let i = 0; i < 12; i++) sum += Number(d12[i]) * (i % 2 === 0 ? 1 : 3);
  return (10 - (sum % 10)) % 10;
}

export const isEan13 = (code: string) => /^\d{13}$/.test(code) && ean13Check(code.slice(0, 12)) === Number(code[12]);

/** The product's item code on a label: exactly 5 digits (its own barcode). */
export const isPlu = (barcode: string) => /^\d{5}$/.test(barcode);

export function weightEan(plu: string, grams: number): string | null {
  if (!isPlu(plu) || !Number.isInteger(grams) || grams < 1 || grams > 99999) return null;      // 99.999 kg at most
  const body = WEIGHT_PREFIX + plu + String(grams).padStart(5, "0");
  return body + ean13Check(body);
}

export function parseWeightEan(code: string): { plu: string; grams: number } | null {
  if (!isEan13(code) || !code.startsWith(WEIGHT_PREFIX)) return null;
  const grams = Number(code.slice(7, 12));
  return grams > 0 ? { plu: code.slice(2, 7), grams } : null;
}

export const qrPayload = (productCode: string, grams: number) => `W|${productCode}|${grams}`;
export function parseQrPayload(text: string): { code: string; grams: number } | null {
  const m = /^W\|([^|]{1,40})\|(\d{1,7})$/.exec(text.trim());
  return m && Number(m[2]) > 0 ? { code: m[1], grams: Number(m[2]) } : null;
}

/** What a scanner read, if it is one of our weighed-pack labels: the product code to look up and the pack's grams. */
export function parseScaleLabel(text: string): { code: string; grams: number } | null {
  const q = parseQrPayload(text);
  if (q) return q;
  const e = parseWeightEan(text.trim());
  return e ? { code: e.plu, grams: e.grams } : null;
}

// --- EAN-13 drawing -------------------------------------------------------------------------------------------------------------------------------
const L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"];
const R = L.map((s) => [...s].map((b) => (b === "0" ? "1" : "0")).join(""));
const G = R.map((s) => [...s].reverse().join(""));
const PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"];

/** The 95 modules (1 = bar) of an EAN-13 code. */
export function ean13Bits(code: string): string {
  if (!isEan13(code)) throw new Error("Not a valid EAN-13 code.");
  const d = [...code].map(Number);
  const par = PARITY[d[0]];
  let bits = "101";
  for (let i = 0; i < 6; i++) bits += (par[i] === "L" ? L : G)[d[i + 1]];
  bits += "01010";
  for (let i = 0; i < 6; i++) bits += R[d[i + 7]];
  return bits + "101";
}

/** The barcode as SVG text, `height` modules tall (bars only; print the digits yourself). Quiet zones of 9 modules each side. */
export function ean13Svg(code: string, height = 60): string {
  const bits = ean13Bits(code);
  const quiet = 9;
  let rects = "";
  for (let i = 0; i < bits.length; ) {
    if (bits[i] === "0") { i++; continue; }
    let j = i;
    while (j < bits.length && bits[j] === "1") j++;
    rects += `<rect x="${i + quiet}" y="0" width="${j - i}" height="${height}"/>`;
    i = j;
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${bits.length + quiet * 2} ${height}" preserveAspectRatio="none" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><g fill="#000">${rects}</g></svg>`;
}
