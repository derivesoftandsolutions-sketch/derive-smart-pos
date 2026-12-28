"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, Camera, CheckCircle2, ScanLine, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { liveCameraAllowed, makeCodeReader, type CodeReader } from "@/lib/codeReader";
import { useScanToCart, type ScanResult } from "../api";

/** Scan mode for a phone or tablet: its rear camera is the scanner. Live camera where the browser allows it (HTTPS), otherwise a photo of the code. */
export function CameraScanPanel({ onClose }: { onClose: () => void }) {
  const scan = useScanToCart();
  const video = useRef<HTMLVideoElement>(null);
  const reader = useRef<CodeReader | null>(null);
  const last = useRef({ code: "", at: 0 });
  const [live, setLive] = useState(liveCameraAllowed());
  const [note, setNote] = useState("");
  const [status, setStatus] = useState<ScanResult | null>(null);
  const [added, setAdded] = useState(0);

  const handle = useCallback(async (code: string) => {
    const now = Date.now();
    if (code === last.current.code && now - last.current.at < 2000) return;   // the same pack held in front of the camera adds once
    last.current = { code, at: now };
    const r = await scan(code);
    navigator.vibrate?.(r.ok ? 60 : [80, 60, 80]);
    setStatus(r);
    if (r.ok) setAdded((n) => n + 1);
  }, [scan]);

  useEffect(() => {
    if (!live) return;
    let stream: MediaStream | null = null, timer = 0, gone = false;
    (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
        reader.current = await makeCodeReader();
        if (gone || !video.current) return stream.getTracks().forEach((t) => t.stop());
        video.current.srcObject = stream;
        await video.current.play();
        let busy = false;
        timer = window.setInterval(async () => {
          if (busy || !video.current || video.current.readyState < 2) return;
          busy = true;
          try { const code = await reader.current?.read(video.current); if (code) await handle(code); } finally { busy = false; }
        }, 200);
      } catch {
        if (!gone) { setNote("The camera could not be opened. Allow the camera for this page, or take a photo of the code instead."); setLive(false); }
      }
    })();
    return () => { gone = true; window.clearInterval(timer); stream?.getTracks().forEach((t) => t.stop()); };
  }, [live, handle]);

  async function onPhoto(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setStatus(null);
    try {
      reader.current ??= await makeCodeReader();
      const bitmap = await createImageBitmap(file);
      const code = await reader.current.read(bitmap);
      bitmap.close?.();
      if (code) await handle(code);
      else setStatus({ ok: false, message: "No code found in that photo. Move closer, keep it flat and well lit, and try again." });
    } catch {
      setStatus({ ok: false, message: "That photo could not be read. Try again." });
    }
  }

  return (
    <div className="space-y-2 rounded-xl border-2 border-primary/60 bg-primary/5 p-3" data-testid="camera-scan-panel">
      <div className="flex items-center gap-2">
        <ScanLine className="h-4 w-4 animate-pulse text-primary" />
        <p className="flex-1 text-sm font-medium">{live ? "Point the camera at the QR code or barcode." : "Take a photo of the QR code or barcode."}</p>
        {added > 0 && <span className="text-xs text-muted-foreground" data-testid="camera-added">{added} added</span>}
        <Button size="icon" variant="ghost" className="h-9 w-9" aria-label="Close scan mode" onClick={onClose}><X className="h-4 w-4" /></Button>
      </div>
      {live
        ? <video ref={video} playsInline muted className="aspect-[4/3] w-full rounded-lg bg-black object-cover" data-testid="camera-video" />
        : <label className="flex h-12 cursor-pointer items-center justify-center gap-2 rounded-md bg-primary text-sm font-medium text-primary-foreground" data-testid="camera-photo-button">
            <Camera className="h-4 w-4" />Take photo of the code
            <input type="file" accept="image/*" capture="environment" className="sr-only" onChange={onPhoto} data-testid="camera-photo-input" />
          </label>}
      {!live && !note && <p className="text-xs text-muted-foreground">Live scanning needs the shop opened over HTTPS (the owner starts it with npm run dev:https), so the phone's own camera takes a photo instead. Scan one item at a time.</p>}
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
      {status && (
        <p role="status" className={`flex items-center gap-1.5 text-sm ${status.ok ? "text-emerald-600" : "text-destructive"}`}>
          {status.ok ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}{status.message}
        </p>
      )}
    </div>
  );
}
