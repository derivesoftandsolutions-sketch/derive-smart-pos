/** Reads lines from a scale on a COM port through the browser's Web Serial (Chrome and Edge, over https or localhost).
 *  RS-232 scales (with a USB adapter) and USB scales that appear as a COM port both work the same way: they are just a serial port.
 *  The browser asks the shopkeeper once to pick the port; afterwards the same port is found again without asking. */
import { unescapeCommand } from "./logic";

export interface PortSettings { baud: number; data_bits: number; stop_bits: number; parity: string; flow: string; poll_command: string; poll_ms: number }

interface SerialPortLike {
  open(o: { baudRate: number; dataBits: number; stopBits: number; parity: string; flowControl: string; bufferSize?: number }): Promise<void>;
  close(): Promise<void>;
  readable: ReadableStream<Uint8Array> | null;
  writable: WritableStream<Uint8Array> | null;
  getInfo?: () => { usbVendorId?: number; usbProductId?: number };
}
interface SerialApi { requestPort(): Promise<SerialPortLike>; getPorts(): Promise<SerialPortLike[]>; addEventListener(t: string, f: () => void): void; removeEventListener(t: string, f: () => void): void }
const api = (): SerialApi | undefined => (typeof navigator === "undefined" ? undefined : (navigator as unknown as { serial?: SerialApi }).serial);

export const serialSupported = () => !!api();

export interface LinkHandlers { onLine: (line: string) => void; onClosed: (reason: string) => void }

export class SerialLink {
  private port: SerialPortLike | null = null;
  private reader: ReadableStreamDefaultReader<Uint8Array> | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;
  private closing = false;
  private s: PortSettings;
  private h: LinkHandlers;
  constructor(s: PortSettings, h: LinkHandlers) { this.s = s; this.h = h; }

  /** The port the shopkeeper chose earlier, if the browser still remembers it. */
  static async remembered(): Promise<SerialPortLike | null> {
    try { return (await api()?.getPorts())?.[0] ?? null; } catch { return null; }
  }
  /** Must be called from a click: the browser shows its port chooser. */
  static async choose(): Promise<SerialPortLike> {
    const a = api();
    if (!a) throw new Error("This browser cannot read a scale. Use Chrome or Edge.");
    return a.requestPort();
  }
  static portName(p: SerialPortLike): string {
    const i = p.getInfo?.();
    return i?.usbVendorId ? `USB ${i.usbVendorId.toString(16)}:${(i.usbProductId ?? 0).toString(16)}` : "COM port";
  }

  async open(port: SerialPortLike): Promise<void> {
    this.port = port;
    this.closing = false;
    await port.open({ baudRate: this.s.baud, dataBits: this.s.data_bits, stopBits: this.s.stop_bits, parity: this.s.parity, flowControl: this.s.flow === "hardware" ? "hardware" : "none", bufferSize: 4096 });
    void this.readLoop(port);
    const cmd = unescapeCommand(this.s.poll_command);
    if (cmd && port.writable) {
      const bytes = Uint8Array.from(cmd, (c) => c.charCodeAt(0) & 0xff);
      this.timer = setInterval(() => {
        const w = port.writable?.getWriter();
        if (!w) return;
        w.write(bytes).catch(() => undefined).finally(() => w.releaseLock());
      }, this.s.poll_ms);
    }
  }

  private async readLoop(port: SerialPortLike) {
    let buf = "";
    const dec = new TextDecoder("latin1");
    try {
      while (port.readable && !this.closing) {
        this.reader = port.readable.getReader();
        try {
          for (;;) {
            const { value, done } = await this.reader.read();
            if (done) break;
            buf += dec.decode(value);
            const parts = buf.split(/[\r\n\x03]+/);                    // a line ends with CR, LF or ETX
            buf = parts.pop() ?? "";
            for (const p of parts) if (p.trim()) this.h.onLine(p);
            if (buf.length > 200) { this.h.onLine(buf); buf = ""; }     // a scale that never ends its lines: hand over what we have
          }
        } finally { this.reader.releaseLock(); this.reader = null; }
        if (!this.closing) break;
      }
      if (!this.closing) this.h.onClosed("The scale stopped sending. Check the cable and that the scale is on.");
    } catch (e) {
      if (!this.closing) this.h.onClosed(e instanceof Error ? e.message : "The scale connection broke.");
    }
  }

  async close(): Promise<void> {
    this.closing = true;
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
    try { await this.reader?.cancel(); } catch { /* already closed */ }
    try { await this.port?.close(); } catch { /* already closed */ }
    this.port = null;
  }
}
