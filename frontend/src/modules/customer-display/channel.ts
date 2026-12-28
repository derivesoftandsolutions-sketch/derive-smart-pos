/** The customer-facing screen is a second window of the same browser (for a monitor facing the customer). The billing screen posts what to show;
 *  the display window listens. Nothing goes through the server, so it works offline and shows nothing to anyone else. */
export interface DisplayLine { name: string; qty: string; amount: string }
export interface DisplayState {
  shop: string;
  weight: { text: string; stable: boolean } | null;     // the scale's weight, when a scale is in use
  lines: DisplayLine[];
  total: string;                                        // already formatted, like ₹135.00
  discount: string;                                     // "" when none
  thanks: string;                                       // "" or the total of the bill just saved
}
export const EMPTY: DisplayState = { shop: "", weight: null, lines: [], total: "", discount: "", thanks: "" };
export const CHANNEL = "dsp-customer-display";

let last: DisplayState = EMPTY;
let chan: BroadcastChannel | null = null;
let thanksTimer: ReturnType<typeof setTimeout> | null = null;

function open(): BroadcastChannel | null {
  if (typeof BroadcastChannel === "undefined") return null;
  if (!chan) {
    chan = new BroadcastChannel(CHANNEL);
    chan.onmessage = (e: MessageEvent) => { if (e.data?.ask) chan?.postMessage({ state: last }); };      // a display window just opened: tell it what is on now
  }
  return chan;
}

/** Billing screen side: change what the display shows. Only the fields given change. */
export function publish(patch: Partial<DisplayState>) {
  last = { ...last, ...patch };
  open()?.postMessage({ state: last });
}

/** The bill was saved: say thank you for a few seconds. */
export function publishThanks(total: string) {
  publish({ thanks: total });
  if (thanksTimer) clearTimeout(thanksTimer);
  thanksTimer = setTimeout(() => publish({ thanks: "" }), 6000);
}

/** Display window side. Returns a function that stops listening. */
export function listen(onState: (s: DisplayState) => void): () => void {
  if (typeof BroadcastChannel === "undefined") return () => undefined;
  const c = new BroadcastChannel(CHANNEL);
  c.onmessage = (e: MessageEvent) => { if (e.data?.state) onState(e.data.state as DisplayState); };
  c.postMessage({ ask: true });
  return () => c.close();
}

export function openDisplayWindow() {
  window.open("/customer-display", "dsp-customer-display", "popup=yes,width=1000,height=700");
}
