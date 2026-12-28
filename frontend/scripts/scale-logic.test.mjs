import assert from "node:assert/strict";
import { parseLine, Stabilizer, basket, qtyFromGrams, gramsFromQty, kgText, unescapeCommand } from "../src/modules/scales/logic.ts";
const A = { profile: "auto", unit: "auto", pattern: "" };
const t = (l, c = A) => parseLine(l, c);
// status style
assert.deepEqual(t("ST,GS,  1.250 kg"), { grams: 1250, stable: true });
assert.deepEqual(t("US,GS,  0.820 kg"), { grams: 820, stable: false });
assert.deepEqual(t("ST,GS,+  0.000kg"), { grams: 0, stable: true });
assert.deepEqual(t("ST,+001.250  g"), { grams: 1, stable: true });          // grams unit: 1.250 g -> rounds to 1 g
assert.deepEqual(t("ST,+001250  g"), { grams: 1250, stable: true });
// auto
assert.deepEqual(t("   2.340 kg"), { grams: 2340, stable: null });
assert.deepEqual(t("W: 0.750kg"), { grams: 750, stable: null });
assert.deepEqual(t("  1.250"), { grams: 1250, stable: null });
assert.equal(t("TARE 0.100 kg"), null);
assert.equal(t("Price 40.00"), null);
assert.equal(t(""), null);
assert.equal(t("hello"), null);
assert.deepEqual(t("\x02  1.250 kg\x03"), { grams: 1250, stable: null });
// unit set in settings beats the line / bare numbers
assert.deepEqual(t("  250", { ...A, unit: "g" }), { grams: 250, stable: null });
assert.deepEqual(t("1.5", { ...A, profile: "weight_only", unit: "lb" }), { grams: 680, stable: null });
assert.deepEqual(t("1.250", { ...A, profile: "weight_only" }), { grams: 1250, stable: null });
assert.equal(t("ST,GS,1 kg", { ...A, profile: "weight_only" }), null);
assert.equal(t("hello", { ...A, profile: "status_comma" }), null);
// custom
const C = { profile: "custom", unit: "auto", pattern: "^N\\s*(?<stable>[SU])\\s*(?<weight>[0-9.]+)\\s*(?<unit>kg|g)" };
assert.deepEqual(t("N S 12.500 kg", C), { grams: 12500, stable: true });
assert.deepEqual(t("N U 0.500 g", C), { grams: 1, stable: false });
assert.equal(t("garbage", C), null);
assert.equal(t("1.0", { ...C, pattern: "(" }), null);                      // a broken pattern never throws
// stabilizer: software
let s = new Stabilizer({ stable_ms: 600, noise_g: 5 });
assert.equal(s.push(1000, null, 0).stable, false);
assert.equal(s.push(1002, null, 300).stable, false);
assert.equal(s.push(1003, null, 650).stable, true);
assert.equal(s.push(1200, null, 700).stable, false);                       // moved: starts over
// stabilizer: the scale's own word wins
assert.equal(s.push(500, true, 800).stable, true);
assert.equal(s.push(500, false, 5000).stable, false);
// basket
assert.equal(basket(0, 0, 5, 5).status, "empty");
assert.deepEqual(basket(3000, 1000, 5, 5), { onScale: 3000, billed: 1000, unassigned: 2000, status: "ready" });
assert.equal(basket(3000, 3000, 5, 5).status, "balanced");
assert.equal(basket(3002, 3000, 5, 5).status, "balanced");                 // noise
assert.equal(basket(2000, 3000, 5, 5).status, "removed");
assert.equal(basket(0, 1000, 5, 5).status, "removed");                     // everything taken off
// quantities
assert.equal(qtyFromGrams("kg", 2350), 2350);
assert.equal(qtyFromGrams("g", 250), 250000);
assert.equal(qtyFromGrams("pcs", 250), null);
assert.equal(gramsFromQty("kg", 2350), 2350);
assert.equal(gramsFromQty("g", 250000), 250);
assert.equal(kgText(1250), "1.250 kg"); assert.equal(kgText(5), "0.005 kg"); assert.equal(kgText(-500), "-0.500 kg");
assert.equal(unescapeCommand("W\\r\\n"), "W\r\n"); assert.equal(unescapeCommand("\\x05"), "\x05");
console.log("scale logic: all checks passed");
