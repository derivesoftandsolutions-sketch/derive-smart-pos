import { qrSvg } from "@/lib/qr";
import { LABEL_SIZES, type LabelSize } from "@/components/shared/qr/qrLabel";
import { ean13Svg } from "./labels";

export { LABEL_SIZES };
const esc = (t: string) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] as string);

export interface PackLabel { title: string; weight: string; price: string; date: string; kind: "ean" | "qr"; code: string; size: LabelSize; copies: number }

/** The pages to print for a weighed pack: name, weight, price, packing date and the code. One label per page. */
export async function packLabelHtml(l: PackLabel): Promise<string> {
  const { size } = l;
  const code = l.kind === "ean"
    ? `<div class="bars">${ean13Svg(l.code, 60)}</div><div class="digits">${esc(l.code)}</div>`
    : `<div class="qrbox">${(await qrSvg(l.code, { margin: 0 })).replace("<svg ", '<svg class="qr" ')}</div>`;
  const text = `<div class="title">${esc(l.title)}</div><div class="line"><b>${esc(l.weight)}</b><b>${esc(l.price)}</b></div><div class="date">Packed ${esc(l.date)}</div>`;
  const one = l.kind === "ean" ? `<div class="label col">${text}${code}</div>` : `<div class="label row"><div class="qrcol">${code}</div><div class="txt">${text}</div></div>`;
  const q = Math.min(size.h - 4, size.w * 0.45);
  return `<style>
    @page { size: ${size.w}mm ${size.h}mm; margin: 0 }
    * { box-sizing: border-box } body { margin: 0; font-family: Arial, sans-serif }
    .label { width: ${size.w}mm; height: ${size.h}mm; padding: 1.6mm 2mm; page-break-after: always; overflow: hidden }
    .col { display: flex; flex-direction: column; gap: .6mm } .row { display: flex; align-items: center; gap: 2mm }
    .title { font-size: 3.3mm; font-weight: bold; line-height: 1.1; max-height: 7.5mm; overflow: hidden }
    .line { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 2mm; font-size: 3.2mm } .date { font-size: 2.4mm; color: #333 }
    .bars svg { width: 100%; height: ${Math.max(6, size.h - 18)}mm; display: block } .digits { text-align: center; font: 2.8mm monospace; letter-spacing: .3mm }
    .qr { width: ${q}mm; height: ${q}mm; flex: none } .txt { min-width: 0; flex: 1 }
  </style>${Array.from({ length: l.copies }, () => one).join("")}`;
}
