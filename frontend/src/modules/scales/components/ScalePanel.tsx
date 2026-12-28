"use client";
import { useEffect, useMemo, useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { AlertTriangle, Plug, Scale as ScaleIcon, Search } from "lucide-react";
import { toast } from "sonner";
import { get } from "@/lib/api";
import { cn, rupees } from "@/lib/utils";
import { usePos } from "@/store/pos.store";
import type { Product } from "@/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useCatalogSettings, useProducts } from "@/modules/catalog/api";
import { useScaleSettings } from "../api";
import { basket, byWeight, kgText, qtyFromGrams, type Mode } from "../logic";
import { useScale } from "../scale.store";
import { useScaleLink } from "../useScaleLink";
import { PackLabelDialog } from "./PackLabelDialog";

const MODE_KEY = "dsp.scale.mode";
const SIM_STEPS = [250, 500, 1000, 2000] as const;
const loadMode = (): "basket" | "single" => { try { return localStorage.getItem(MODE_KEY) === "single" ? "single" : "basket"; } catch { return "basket"; } };

/** The weighing scale on the billing screen: live weight, the loose items pinned by the shop, and what is on the scale but not yet on the bill. */
export function ScalePanel() {
  const { data: cfg } = useScaleSettings();
  useScaleLink(cfg);
  const { status, message, grams, stable, simulating } = useScale();
  const lines = usePos((s) => s.lines);
  const addScale = usePos((s) => s.addScale);
  const stockRule = useCatalogSettings();
  const [picked, setPicked] = useState<"basket" | "single">("basket");
  const [done, setDone] = useState(false);            // single mode: the item just billed is still on the pan
  const [q, setQ] = useState("");
  const [pack, setPack] = useState(false);                       // weigh a pack and print its label instead of billing it
  const [label, setLabel] = useState<{ product: Product; grams: number } | null>(null);
  useEffect(() => setPicked(loadMode()), []);
  const mode: Exclude<Mode, "both"> = cfg?.mode === "both" || !cfg ? picked : cfg.mode;
  useEffect(() => { if (cfg && grams < cfg.min_g) setDone(false); }, [grams, cfg]);

  const pinned = useQueries({ queries: (cfg?.pins ?? []).map((id) => ({ queryKey: ["products", "item", id], queryFn: async () => (await get<{ product: Product }>(`/catalog/products/${id}/`)).product, retry: false })) });
  const tiles = useMemo(() => pinned.map((p) => p.data).filter((p): p is Product => !!p && p.is_active && byWeight(p.unit)), [pinned]);
  const found = useProducts({ q: q.trim(), category: "", brand: "", low: false, hidden: false, offset: 0 });
  const results = q.trim().length >= 2 ? (found.data?.products ?? []).filter((p) => byWeight(p.unit)).slice(0, 6) : [];

  if (!cfg?.enabled) return null;
  const billed = lines.reduce((a, l) => a + (l.scaleG ?? 0), 0);
  const b = basket(grams, billed, cfg.min_g, cfg.noise_g);
  const take = pack ? (grams >= cfg.min_g ? grams : 0) : mode === "basket" ? (b.status === "ready" ? b.unassigned : 0) : (grams >= cfg.min_g && !done ? grams : 0);
  const ready = take > 0 && stable && status === "connected";

  function setMode(m: "basket" | "single") { setPicked(m); try { localStorage.setItem(MODE_KEY, m); } catch { /* the choice lasts until reload */ } }
  function assign(p: Product) {
    if (!ready) return void toast.error(take > 0 ? "Wait for the weight to settle." : mode === "single" && done ? "Take the last item off the scale first." : "Put the item on the scale first.");
    const qty = qtyFromGrams(p.unit, take);
    if (pack && qty !== null) { setLabel({ product: p, grams: take }); setQ(""); return; }
    if (qty === null) return void toast.error(`${p.name} is not sold by weight.`);
    const inCart = lines.find((l) => l.product.id === p.id)?.qtyMilli ?? 0;
    if (p.track_stock && !stockRule.data?.allow_negative_stock && inCart + qty > p.stock_milli) return void toast.error(`Only ${p.stock} ${p.unit} of ${p.name} in stock.`);
    addScale(p, qty, take);
    setQ("");
    if (mode === "single") setDone(true);
  }

  return (
    <section className="rounded-2xl border border-indigo-500/20 bg-gradient-to-br from-indigo-500/5 to-violet-500/5 p-3 shadow-sm" data-testid="scale-panel" aria-label="Weighing scale">
      <div className="flex flex-wrap items-center gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-600"><ScaleIcon className="h-5 w-5" /></span>
        <div>
          <p className="text-3xl font-bold leading-none tabular-nums" data-testid="scale-weight">{status === "connected" || status === "no_data" ? kgText(grams) : "— kg"}</p>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-muted-foreground" data-testid="scale-state">
            <span className={cn("h-2 w-2 rounded-full", status === "connected" && stable ? "bg-emerald-500" : status === "connected" ? "animate-pulse bg-amber-500" : "bg-muted-foreground/40")} data-testid="scale-stable" data-stable={stable} />
            {status === "connected" ? (stable ? "Steady" : "Settling…") : status === "connecting" ? "Connecting…" : status === "no_data" ? "No data" : "Not connected"}
            {simulating && <span className="rounded bg-amber-500/15 px-1.5 text-amber-700 dark:text-amber-300">test scale</span>}
          </p>
        </div>
        {cfg.mode === "both" && !pack && (
          <div className="ml-auto inline-flex rounded-lg border bg-background p-0.5 text-xs" role="group" aria-label="Weighing mode">
            {([["basket", "Basket"], ["single", "One by one"]] as const).map(([m, label]) => (
              <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)} className={cn("rounded-md px-2.5 py-1 font-medium", mode === m ? "bg-indigo-600 text-white" : "text-muted-foreground hover:text-foreground")}>{label}</button>
            ))}
          </div>
        )}
        {(status === "needs_port" || status === "error" || status === "no_data") && !simulating && cfg.connection === "serial" && (
          <Button size="sm" variant="outline" className={cfg.mode === "both" ? "" : "ml-auto"} onClick={() => void useScale.getState().choosePort(cfg)}><Plug className="mr-1.5 h-4 w-4" />Connect scale</Button>
        )}
      </div>

      <label className="mt-2 inline-flex cursor-pointer items-center gap-2 text-xs text-muted-foreground"><input type="checkbox" checked={pack} onChange={(e) => setPack(e.target.checked)} className="h-3.5 w-3.5" data-testid="pack-toggle" />Weigh packs and print labels (not for this bill)</label>
      {message && status !== "connected" && <p className="mt-2 flex items-start gap-1.5 text-xs text-amber-700 dark:text-amber-300" role="status"><AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />{message}</p>}

      {!pack && mode === "basket" && status === "connected" && (
        <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs" data-testid="scale-basket">
          <div className="rounded-lg bg-background/70 p-1.5"><p className="text-muted-foreground">On scale</p><p className="font-semibold tabular-nums" data-testid="scale-onscale">{kgText(b.onScale)}</p></div>
          <div className="rounded-lg bg-background/70 p-1.5"><p className="text-muted-foreground">On the bill</p><p className="font-semibold tabular-nums" data-testid="scale-billed">{kgText(b.billed)}</p></div>
          <div className={cn("rounded-lg p-1.5", b.status === "ready" ? "bg-indigo-600 text-white" : b.status === "removed" ? "bg-destructive/15 text-destructive" : "bg-background/70")}>
            <p className={b.status === "ready" ? "opacity-80" : "text-muted-foreground"}>{b.status === "removed" ? "Taken off" : "To give a name"}</p>
            <p className="font-semibold tabular-nums" data-testid="scale-unassigned">{kgText(Math.abs(b.unassigned))}</p>
          </div>
        </div>
      )}
      {!pack && mode === "basket" && b.status === "removed" && status === "connected" && (
        <p className="mt-2 text-xs font-medium text-destructive" data-testid="scale-removed">{kgText(-b.unassigned)} is gone from the scale but still on the bill. Reduce or remove that item below.</p>
      )}
      {mode === "single" && done && grams >= cfg.min_g && <p className="mt-2 text-xs text-muted-foreground" data-testid="scale-single-wait">Added. Take it off the scale for the next item.</p>}

      {status === "connected" && (
        <div className="mt-3 space-y-2">
          <p className="text-xs text-muted-foreground">{pack ? (ready ? <>Tap the item to print a label for <b className="text-foreground">{kgText(take)}</b></> : "Put one pack on the scale, then tap its name.") : ready ? <>Tap the item for <b className="text-foreground">{kgText(take)}</b></> : mode === "basket" ? "Put the next item on the scale, then tap its name." : done ? "" : "Put one item on the scale, then tap its name."}</p>
          <div className="flex flex-wrap gap-2">
            {tiles.map((p) => (
              <button key={p.id} type="button" disabled={!ready} onClick={() => assign(p)} data-testid="scale-tile"
                className="rounded-xl border bg-card px-3 py-1.5 text-left text-sm shadow-sm transition-colors enabled:hover:border-indigo-500 enabled:hover:bg-indigo-500/10 disabled:cursor-not-allowed disabled:opacity-50">
                <span className="block font-medium leading-tight">{p.name}</span>
                <span className="text-xs text-muted-foreground">{rupees(p.price_paise)}/{p.unit}{ready && p.unit === "kg" ? ` · ≈ ${rupees(Math.round((p.price_paise * take) / 1000))}` : ""}</span>
              </button>
            ))}
            {tiles.length === 0 && <p className="text-xs text-muted-foreground">Pin your loose items in Store Settings → Scale to get one-tap buttons.</p>}
          </div>
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Another item by name…" aria-label="Find an item to weigh" className="h-9 pl-8" />
            {results.length > 0 && (
              <ul className="absolute z-10 mt-1 w-full overflow-hidden rounded-lg border bg-popover shadow-md" data-testid="scale-results">
                {results.map((p) => <li key={p.id}><button type="button" className="flex w-full justify-between px-3 py-2 text-left text-sm hover:bg-accent" onClick={() => assign(p)}><span>{p.name}</span><span className="text-muted-foreground">{rupees(p.price_paise)}/{p.unit}</span></button></li>)}
              </ul>
            )}
          </div>
          {simulating && (
            <div className="flex flex-wrap items-center gap-1.5 border-t pt-2" data-testid="sim-controls">
              <span className="text-xs text-muted-foreground">Test scale:</span>
              {SIM_STEPS.map((g) => <Button key={g} size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => useScale.getState().simAdd(g)}>+{g >= 1000 ? `${g / 1000} kg` : `${g} g`}</Button>)}
              <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => useScale.getState().simAdd(-250)}>−250 g</Button>
              <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => useScale.getState().simClear()}>Empty</Button>
            </div>
          )}
        </div>
      )}
    <PackLabelDialog open={!!label} onOpenChange={(o) => !o && setLabel(null)} product={label?.product ?? null} grams={label?.grams ?? 0} />
    </section>
  );
}
