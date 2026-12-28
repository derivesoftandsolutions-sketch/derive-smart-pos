"use client";
import { useState } from "react";
import { Plug, Unplug } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ScaleSettings } from "../api";
import { kgText, parseLine, SAMPLES } from "../logic";
import { useScale } from "../scale.store";
import { useScaleLink } from "../useScaleLink";

/** Try the scale before using it: the live weight, the raw lines it sends and what each one was understood as. Also checks a pasted sample line without any hardware. */
export function ScaleTestPanel({ cfg }: { cfg: ScaleSettings }) {
  useScaleLink(cfg, true);
  const { status, message, grams, stable, raw, simulating } = useScale();
  const [sample, setSample] = useState("");
  const got = sample.trim() ? parseLine(sample, cfg) : undefined;
  const live = status === "connected" || status === "no_data";
  return (
    <div className="space-y-4 rounded-lg border p-4" data-testid="scale-test">
      <div className="flex flex-wrap items-center gap-3">
        <div>
          <p className="text-3xl font-bold tabular-nums" data-testid="test-weight">{live ? kgText(grams) : "— kg"}</p>
          <p className="text-xs text-muted-foreground" data-testid="test-state">
            {status === "connected" ? (stable ? "Steady" : "Settling…") : status === "needs_port" ? "Choose the port" : status === "no_data" ? "No data" : status === "connecting" ? "Connecting…" : status === "unsupported" ? "Browser not supported" : status === "error" ? "Problem" : "Off"}
            {simulating ? " · test scale" : ""}
          </p>
        </div>
        {!simulating && cfg.connection === "serial" && (
          <div className="ml-auto flex gap-2">
            <Button size="sm" onClick={() => void useScale.getState().choosePort(cfg)}><Plug className="mr-1.5 h-4 w-4" />{live ? "Choose another port" : "Connect scale"}</Button>
            {live && <Button size="sm" variant="outline" onClick={() => void useScale.getState().stop()}><Unplug className="mr-1.5 h-4 w-4" />Disconnect</Button>}
          </div>
        )}
      </div>
      {message && <p className="text-sm text-amber-700 dark:text-amber-300" role="status">{message}</p>}
      {simulating && (
        <div className="flex flex-wrap gap-2">
          {[250, 500, 1000, 2000].map((g) => <Button key={g} size="sm" variant="outline" onClick={() => useScale.getState().simAdd(g)}>+{g >= 1000 ? `${g / 1000} kg` : `${g} g`}</Button>)}
          <Button size="sm" variant="ghost" onClick={() => useScale.getState().simClear()}>Empty</Button>
        </div>
      )}
      <div>
        <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">What the scale sends</p>
        {raw.length === 0 ? <p className="text-sm text-muted-foreground">Nothing yet. Put something on the scale.</p> : (
          <ul className="max-h-44 divide-y overflow-y-auto rounded-md border font-mono text-xs" data-testid="raw-lines">
            {raw.map((r, i) => (
              <li key={`${r.at}-${i}`} className="flex items-center justify-between gap-3 px-2 py-1">
                <span className="truncate">{JSON.stringify(r.text).slice(1, -1)}</span>
                <span className={r.grams === null ? "text-destructive" : "text-emerald-600"}>{r.grams === null ? "not understood" : `${kgText(r.grams)}${r.stable === null ? "" : r.stable ? " · steady" : " · moving"}`}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-1 text-xs text-muted-foreground">If every line says “not understood”, change the scale type or the baud rate above.</p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="sample">Check a line (no scale needed)</Label>
        <Input id="sample" value={sample} onChange={(e) => setSample(e.target.value)} placeholder={SAMPLES[cfg.profile === "custom" ? "auto" : cfg.profile][0]} className="max-w-sm font-mono" />
        {got !== undefined && <p className={got ? "text-sm text-emerald-600" : "text-sm text-destructive"} data-testid="sample-result">{got ? `Understood: ${kgText(got.grams)}${got.stable === null ? "" : got.stable ? " (steady)" : " (moving)"}` : "Not understood with the current scale type."}</p>}
      </div>
    </div>
  );
}
