// The ONE place the browser's print dialog is opened for our own pages (labels now; receipts and invoices later).
// It prints from a hidden frame so the app page itself is untouched and no pop-up is needed.
export function printHtml(html: string, title = "Print"): void {
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  Object.assign(frame.style, { position: "fixed", right: "0", bottom: "0", width: "0", height: "0", border: "0" });
  document.body.appendChild(frame);
  const doc = frame.contentDocument;
  if (!doc || !frame.contentWindow) { frame.remove(); return; }
  doc.open();
  doc.write(`<!doctype html><html><head><meta charset="utf-8"><title>${title}</title></head><body>${html}</body></html>`);
  doc.close();
  const win = frame.contentWindow;
  const go = () => { win.focus(); win.print(); setTimeout(() => frame.remove(), 1000); };
  if (doc.readyState === "complete") setTimeout(go, 50); else frame.onload = () => setTimeout(go, 50);
}

export function downloadDataUrl(dataUrl: string, filename: string): void {
  const a = document.createElement("a");
  a.href = dataUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
}
