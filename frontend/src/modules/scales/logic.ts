/** Pure scale logic: no browser, no React. Turns lines from a scale into a weight, decides when a weight is steady, and does the basket sums.
 *  Weights are whole grams (= milli-kilos, the same unit the bill uses for kg products). Never floats past the first conversion. */

export type Profile = "auto" | "status_comma" | "weight_only" | "custom";
export type Unit = "auto" | "kg" | "g" | "lb";
export type Mode = "basket" | "single" | "both";

export interface LineConfig { profile: Profile; unit: Unit; pattern: string }
export interface StableConfig { stable_ms: number; noise_g: number }
export interface Parsed { grams: number; stable: boolean | null }      // stable: true/false when the scale says so, null when it does not

const FACTOR: Record<string, number> = { kg: 1000, g: 1, lb: 453.59237, oz: 28.349523 };
const UNSTABLE = /^(us|u|unstable|m|motion|\?)$/i;

/** "W\r\n" typed in a settings box -> the real characters. Supports \r \n \t \\ and \xNN. */
export function unescapeCommand(text: string): string {
  return text.replace(/\\(x[0-9a-fA-F]{2}|r|n|t|\\)/g, (_, c: string) => (c === "r" ? "\r" : c === "n" ? "\n" : c === "t" ? "\t" : c === "\\" ? "\\" : String.fromCharCode(parseInt(c.slice(1), 16))));
}

function toGrams(value: number, lineUnit: string | undefined, want: Unit): number {
  const unit = want !== "auto" ? want : (lineUnit?.toLowerCase() ?? "kg");     // a unit chosen in settings beats what the line says
  return Math.round(value * (FACTOR[unit] ?? 1000));
}

const num = (t: string) => Number(t.replace(/\s+/g, ""));

/** One line from the scale -> a weight, or null when the line holds none (a header, a tare note, noise). */
export function parseLine(raw: string, cfg: LineConfig): Parsed | null {
  // eslint-disable-next-line no-control-regex
  const line = raw.replace(/[\x00-\x08\x0b-\x1f\x7f]/g, "").trim();
  if (!line) return null;
  if (cfg.profile === "custom") return parseCustom(line, cfg);
  if (cfg.profile === "weight_only") {
    const m = /^([+-]?\d+(?:\.\d+)?|[+-]?\.\d+)\s*(kg|g|lb)?$/i.exec(line);
    return m ? { grams: toGrams(num(m[1]), m[2], cfg.unit), stable: null } : null;
  }
  const sc = /^(ST|US)\s*,(?:\s*([A-Z]{2})\s*,)?\s*([+-]?\s*\d*\.?\d+)\s*(kg|g|lb)?/i.exec(line);       // ST,GS,  1.234 kg   (status first)
  if (sc) return { grams: toGrams(num(sc[3]), sc[4], cfg.unit), stable: sc[1].toUpperCase() === "ST" };
  if (cfg.profile === "status_comma") return null;
  // auto: the first number with a unit; a bare number only when it is the whole line
  if (/\b(tare|price|total|amount|rate|unit\s*price)\b/i.test(line)) return null;
  const withUnit = /([+-]?\d+(?:\.\d+)?|[+-]?\.\d+)\s*(kg|g|lb)\b/i.exec(line);
  const bare = /^[A-Za-z\s,:]{0,6}([+-]?\d+(?:\.\d+)?|[+-]?\.\d+)\s*$/.exec(line);
  const hit = withUnit ?? bare;
  if (!hit) return null;
  const stable = /\b(US|UNSTABLE|MOTION)\b|\?/i.test(line) ? false : /\b(ST|STABLE)\b/i.test(line) ? true : null;
  return { grams: toGrams(num(hit[1]), withUnit ? withUnit[2] : undefined, cfg.unit), stable };
}

function parseCustom(line: string, cfg: LineConfig): Parsed | null {
  let re: RegExp;
  try { re = new RegExp(cfg.pattern, "i"); } catch { return null; }
  const g = re.exec(line)?.groups;
  if (!g?.weight || !Number.isFinite(num(g.weight))) return null;
  return { grams: toGrams(num(g.weight), g.unit, cfg.unit), stable: g.stable === undefined ? null : !UNSTABLE.test(g.stable.trim()) };
}

/** Is this weight steady? A scale that says so is believed; otherwise the weight must stay within `noise_g` for `stable_ms`. */
export class Stabilizer {
  private anchor = NaN;
  private since = 0;
  private cfg: StableConfig;
  constructor(cfg: StableConfig) { this.cfg = cfg; }
  reset() { this.anchor = NaN; }
  push(grams: number, said: boolean | null, now: number): { grams: number; stable: boolean } {
    if (!Number.isFinite(this.anchor) || Math.abs(grams - this.anchor) > this.cfg.noise_g) { this.anchor = grams; this.since = now; }
    if (said !== null) return { grams, stable: said };
    return { grams, stable: now - this.since >= this.cfg.stable_ms };
  }
}

export type BasketStatus = "empty" | "balanced" | "ready" | "removed";
export interface Basket { onScale: number; billed: number; unassigned: number; status: BasketStatus }

/** Basket mode: how much of what is on the scale is not on the bill yet. `billed` = grams already given a product. */
export function basket(onScale: number, billed: number, minG: number, noiseG: number): Basket {
  const unassigned = onScale - billed;
  const status: BasketStatus = onScale < minG && billed === 0 ? "empty" : unassigned >= Math.max(minG, 1) ? "ready" : unassigned < -Math.max(noiseG, 1) ? "removed" : "balanced";
  return { onScale, billed, unassigned, status };
}

/** Bill quantity (milli-units of the product's own unit) for a weight in grams; null when the product is not sold by weight. */
export function qtyFromGrams(unit: string, grams: number): number | null {
  return unit === "kg" ? grams : unit === "g" ? grams * 1000 : null;
}
export function gramsFromQty(unit: string, qtyMilli: number): number {
  return unit === "kg" ? qtyMilli : unit === "g" ? Math.round(qtyMilli / 1000) : 0;
}
export const byWeight = (unit: string) => unit === "kg" || unit === "g";

export function kgText(grams: number): string {
  const sign = grams < 0 ? "-" : "";
  const a = Math.abs(grams);
  return `${sign}${Math.floor(a / 1000)}.${String(a % 1000).padStart(3, "0")} kg`;
}

/** Sample lines for the Test screen and the settings help: what each scale type understands. */
export const SAMPLES: Record<Exclude<Profile, "custom">, string[]> = {
  auto: ["ST,GS,  1.250 kg", "   2.340 kg", "W: 0.750kg"],
  status_comma: ["ST,GS,  1.250 kg", "US,GS,  0.820 kg", "ST,+001.250  g"],
  weight_only: ["1.250", "0.005", "12.500"],
};
