import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { ean13Check, isEan13, weightEan, parseWeightEan, qrPayload, parseQrPayload, parseScaleLabel, ean13Bits, ean13Svg, isPlu } from "../src/modules/scales/labels.ts";
// check digits: known real codes
assert.equal(ean13Check("400638133393"), 1);      // 4006381333931
assert.equal(ean13Check("590123412345"), 7);      // 5901234123457
assert.ok(isEan13("4006381333931")); assert.ok(!isEan13("4006381333932")); assert.ok(!isEan13("123"));
// weighed label: 20 + plu + grams + check
const c = weightEan("00012", 250);
assert.equal(c.length, 13); assert.equal(c.slice(0, 12), "200001200250"); assert.ok(isEan13(c));
assert.deepEqual(parseWeightEan(c), { plu: "00012", grams: 250 });
assert.deepEqual(parseWeightEan(weightEan("12345", 99999)), { plu: "12345", grams: 99999 });
assert.equal(weightEan("12", 250), null); assert.equal(weightEan("00012", 0), null); assert.equal(weightEan("00012", 100000), null); assert.equal(weightEan("00012", 1.5), null);
assert.equal(parseWeightEan("4006381333931"), null);               // an ordinary product barcode is not a weighed label
assert.equal(parseWeightEan(c.slice(0, 12) + ((Number(c[12]) + 1) % 10)), null);   // wrong check digit
assert.equal(parseWeightEan(weightEan("00012", 5).slice(0, 12).replace(/^20/, "21") + "0"), null);   // another prefix
assert.ok(isPlu("00012") && !isPlu("12") && !isPlu("P0001"));
// QR
assert.equal(qrPayload("ITM0004", 250), "W|ITM0004|250");
assert.deepEqual(parseQrPayload("W|ITM0004|250"), { code: "ITM0004", grams: 250 });
assert.equal(parseQrPayload("W|ITM0004|0"), null); assert.equal(parseQrPayload("ITM0004"), null); assert.equal(parseQrPayload("W||5"), null);
assert.deepEqual(parseScaleLabel("W|P00000001|1250"), { code: "P00000001", grams: 1250 });
assert.deepEqual(parseScaleLabel(c), { code: "00012", grams: 250 });
assert.equal(parseScaleLabel("hello"), null);
// drawing: 95 modules, guards in place
const bits = ean13Bits("4006381333931");
assert.equal(bits.length, 95); assert.equal(bits.slice(0, 3), "101"); assert.equal(bits.slice(45, 50), "01010"); assert.equal(bits.slice(92), "101");
assert.throws(() => ean13Bits("4006381333932"));
writeFileSync(process.argv[2] ?? "/tmp/ean.svg", ean13Svg(c, 60));
console.log("label checks: all passed");
