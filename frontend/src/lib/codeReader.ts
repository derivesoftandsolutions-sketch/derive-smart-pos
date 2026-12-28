/** Reads a QR code or barcode from a camera picture. The phone's own detector is used when it has one, otherwise a built-in reader (loaded only when needed). */
type Source = HTMLVideoElement | HTMLImageElement | ImageBitmap;

interface NativeDetector { detect(src: Source): Promise<{ rawValue: string }[]> }
interface NativeDetectorCtor { new (o?: { formats: string[] }): NativeDetector; getSupportedFormats?(): Promise<string[]> }

const WANTED = ["qr_code", "ean_13", "ean_8", "upc_a", "upc_e", "code_128", "code_39", "itf"];

export interface CodeReader { read(src: Source): Promise<string | null> }

export async function makeCodeReader(): Promise<CodeReader> {
  const Native = (globalThis as unknown as { BarcodeDetector?: NativeDetectorCtor }).BarcodeDetector;
  if (Native) {
    try {
      const have = (await Native.getSupportedFormats?.()) ?? WANTED;
      const det = new Native({ formats: WANTED.filter((f) => have.includes(f)) });
      return { read: async (src) => (await det.detect(src))[0]?.rawValue ?? null };
    } catch { /* fall through to the built-in reader */ }
  }
  const { BrowserMultiFormatReader } = await import("@zxing/browser");
  const reader = new BrowserMultiFormatReader();
  const canvas = document.createElement("canvas");
  return {
    async read(src) {
      const w = src instanceof HTMLVideoElement ? src.videoWidth : "naturalWidth" in src ? src.naturalWidth : src.width;
      const h = src instanceof HTMLVideoElement ? src.videoHeight : "naturalHeight" in src ? src.naturalHeight : src.height;
      if (!w || !h) return null;
      canvas.width = w; canvas.height = h;
      canvas.getContext("2d")?.drawImage(src, 0, 0, w, h);
      try { return reader.decodeFromCanvas(canvas).getText(); } catch { return null; }   // nothing readable in this picture
    },
  };
}

/** True where the page may use the live camera (HTTPS or localhost). */
export const liveCameraAllowed = () => typeof window !== "undefined" && window.isSecureContext && !!navigator.mediaDevices?.getUserMedia;
