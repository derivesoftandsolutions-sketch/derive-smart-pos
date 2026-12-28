// The ONE place a QR code is made. Anything that needs a QR (product labels now; batches, customers, invoices later) imports from here.
import QRCode from "qrcode";

export interface QrOptions { margin?: number; level?: "L" | "M" | "Q" | "H" }

/** The QR as SVG text (sharp at any size, good for printing). */
export function qrSvg(text: string, o: QrOptions = {}): Promise<string> {
  return QRCode.toString(text, { type: "svg", margin: o.margin ?? 1, errorCorrectionLevel: o.level ?? "M" });
}

/** The QR as a PNG data address; `px` is the width and height in pixels. */
export function qrPng(text: string, px = 512, o: QrOptions = {}): Promise<string> {
  return QRCode.toDataURL(text, { width: px, margin: o.margin ?? 1, errorCorrectionLevel: o.level ?? "M" });
}

/** An SVG text turned into an address an <img> can show. */
export const svgToSrc = (svg: string) => `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
