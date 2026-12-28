import { qrSvg } from "@/lib/qr";

export interface LabelSize { id: string; label: string; w: number; h: number } // millimetres
export const LABEL_SIZES: LabelSize[] = [
  { id: "50x30", label: "50 × 30 mm (default)", w: 50, h: 30 },
  { id: "40x25", label: "40 × 25 mm", w: 40, h: 25 },
  { id: "70x40", label: "70 × 40 mm", w: 70, h: 40 },
];

const esc = (t: string) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] as string);

/** The page(s) to print: one label per page, `copies` times. Built here so every module prints labels the same way. */
export async function labelHtml(value: string, title: string, subtitle: string, size: LabelSize, copies: number): Promise<string> {
  const svg = (await qrSvg(value, { margin: 0 })).replace("<svg ", `<svg class="qr" `);
  const one = `<div class="label">${svg}<div class="text"><div class="title">${esc(title)}</div>${subtitle ? `<div class="sub">${esc(subtitle)}</div>` : ""}<div class="code">${esc(value)}</div></div></div>`;
  const qr = Math.min(size.h - 4, size.w * 0.5);
  return `<style>
    @page { size: ${size.w}mm ${size.h}mm; margin: 0 }
    * { box-sizing: border-box } body { margin: 0; font-family: Arial, sans-serif }
    .label { width: ${size.w}mm; height: ${size.h}mm; padding: 2mm; display: flex; align-items: center; gap: 2mm; page-break-after: always; overflow: hidden }
    .qr { width: ${qr}mm; height: ${qr}mm; flex: none }
    .text { min-width: 0; flex: 1 } .title { font-size: 3.4mm; font-weight: bold; line-height: 1.15; max-height: 12mm; overflow: hidden }
    .sub { font-size: 3.4mm; margin-top: 1mm } .code { font-size: 2.6mm; margin-top: 1mm; font-family: monospace; word-break: break-all }
  </style>${Array.from({ length: copies }, () => one).join("")}`;
}
