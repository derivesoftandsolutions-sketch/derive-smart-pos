"use client";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";
import { qrSvg, svgToSrc } from "@/lib/qr";

/** Shows the QR of `value`. The one QR component of the app. */
export function QrCode({ value, size = 160, className }: { value: string; size?: number; className?: string }) {
  const [src, setSrc] = useState("");
  useEffect(() => {
    let alive = true;
    qrSvg(value).then((svg) => alive && setSrc(svgToSrc(svg))).catch(() => alive && setSrc(""));
    return () => { alive = false; };
  }, [value]);
  if (!src) return <div style={{ width: size, height: size }} className={cn("rounded-md bg-muted", className)} />;
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} width={size} height={size} alt={`QR code ${value}`} className={cn("rounded-md bg-white", className)} />;
}
