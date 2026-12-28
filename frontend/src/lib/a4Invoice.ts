import { rupees } from "@/lib/utils";
import { giftSentence } from "@/lib/giftText";
import { printHtml } from "@/lib/printHtml";
import type { Invoice } from "@/modules/sales/types";
import { pointsSentence, typedDiscountPaise } from "@/modules/sales/billText";

const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] as string);

/** A tidy A4 copy of a bill, for the browser's print dialog (any ordinary printer, or Save as PDF). */
export function printA4Invoice(i: Invoice): void {
  const rows = (i.lines ?? []).map((l) => `<tr><td>${esc(l.name)}${l.tax_bp ? ` <small>GST ${l.tax_bp / 100}%</small>` : ""}</td><td class="r">${esc(l.qty)} ${esc(l.unit)}</td><td class="r">${rupees(l.price_paise)}</td><td class="r">${rupees(l.gross_paise)}</td></tr>`).join("");
  const sum = (a: string, b: string, strong = false) => `<tr${strong ? ' class="t"' : ""}><td>${a}</td><td class="r">${b}</td></tr>`;
  const html = `<style>
    body{font:13px/1.4 system-ui,Arial,sans-serif;color:#111;margin:24px} h1{font-size:20px;margin:0} .c{text-align:center} .r{text-align:right}
    table{width:100%;border-collapse:collapse;margin-top:14px} th,td{padding:6px 4px;border-bottom:1px solid #ddd;text-align:left} th{font-size:12px;color:#555}
    .sum{width:280px;margin-left:auto} .sum td{border:0;padding:3px 4px} .t td{font-weight:700;font-size:15px;border-top:2px solid #111}
    .x{color:#b00;font-weight:700;border:2px solid #b00;display:inline-block;padding:2px 10px;margin-top:8px} small{color:#666} .g{margin-top:14px;padding:8px 12px;border:2px dashed #111;border-radius:6px;font-weight:700;text-align:center}</style>
    <div class="c"><h1>${esc(i.shop.name || "Shop")}</h1>${i.shop.address ? `<div>${esc(i.shop.address).replace(/\n/g, "<br>")}</div>` : ""}
    <div>${esc([i.shop.phone && `Ph ${i.shop.phone}`, i.shop.gstin && `GSTIN ${i.shop.gstin}`].filter(Boolean).join(" · "))}</div>
    ${i.status === "cancelled" ? '<div class="x">CANCELLED</div>' : ""}</div>
    <p><b>Bill ${esc(i.number)}</b><br>${new Date(i.created_at).toLocaleString("en-IN")} · ${esc(i.cashier_name)}</p>
    ${i.customer_gstin ? `<p>Buyer: ${esc(i.customer_name)} · GSTIN ${esc(i.customer_gstin)}</p>` : ""}
    <table><thead><tr><th>Item</th><th class="r">Qty</th><th class="r">Rate</th><th class="r">Amount</th></tr></thead><tbody>${rows}</tbody></table>
    <table class="sum">${sum("Subtotal", rupees(i.subtotal_paise))}${i.offers.map((o) => sum("Offer: " + esc(o.name), "- " + rupees(o.amount_paise))).join("")}${typedDiscountPaise(i) > 0 ? sum(i.coupon_code ? "Coupon " + i.coupon_code : "Discount", "- " + rupees(typedDiscountPaise(i))) : ""}${i.loyalty?.redeemed ? sum("Points used (" + i.loyalty.redeemed + ")", "- " + rupees(i.loyalty.discount_paise ?? 0)) : ""}${i.tax_paise ? sum("GST", rupees(i.tax_paise)) : ""}${sum("Total", rupees(i.total_paise), true)}</table>
    ${pointsSentence(i) ? `<div class="g">⭐ ${esc(pointsSentence(i))}</div>` : ""}
    ${(i.gifts ?? []).map((g) => `<div class="g">🎁 ${esc(giftSentence(g))}</div>`).join("")}
    ${i.shop.terms ? `<p><small>${esc(i.shop.terms).replace(/\n/g, "<br>")}</small></p>` : ""}${i.shop.footer ? `<p class="c">${esc(i.shop.footer)}</p>` : ""}`;
  printHtml(html, `Bill ${i.number}`);
}
