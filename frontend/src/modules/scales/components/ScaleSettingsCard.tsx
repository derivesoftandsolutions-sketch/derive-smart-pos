"use client";
import { useEffect, useState } from "react";
import { useQueries } from "@tanstack/react-query";
import { Lock, X } from "lucide-react";
import { toast } from "sonner";
import { get } from "@/lib/api";
import type { Product } from "@/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { useProducts } from "@/modules/catalog/api";
import { useMakeHelperToken, useSaveScaleSettings, useScaleSettings, type ScaleSettings } from "../api";
import { byWeight, SAMPLES } from "../logic";
import { serialSupported } from "../serial";
import { ScaleTestPanel } from "./ScaleTestPanel";

const BAUDS = [1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200];
const TYPES = [["auto", "Automatic (most scales)"], ["status_comma", "Status first: ST,GS,  1.250 kg"], ["weight_only", "Weight only: 1.250"], ["custom", "Custom pattern"]] as const;

function Field({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return <div className="space-y-1.5"><Label htmlFor={id}>{label}</Label>{children}</div>;
}

/** Everything about the weighing scale: USB or RS-232 connection, how the shop weighs (basket, one by one or both), the scale's line format, and the pinned loose items. */
export function ScaleSettingsCard() {
  const { data } = useScaleSettings();
  const save = useSaveScaleSettings();
  const [v, setV] = useState<ScaleSettings | null>(null);
  const [find, setFind] = useState("");
  const makeToken = useMakeHelperToken();
  const [token, setToken] = useState("");
  useEffect(() => { if (data) setV(data); }, [data]);
  const pins = useQueries({ queries: (v?.pins ?? []).map((id) => ({ queryKey: ["products", "item", id], queryFn: async () => (await get<{ product: Product }>(`/catalog/products/${id}/`)).product, retry: false })) });
  const found = useProducts({ q: find.trim(), category: "", brand: "", low: false, hidden: false, offset: 0 });
  if (!data || !v) return <Skeleton className="h-96 w-full max-w-3xl" />;
  if (!data.allowed) return <Card className="max-w-xl"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Weighing scales are not included in your plan.</p></CardContent></Card>;
  const set = <K extends keyof ScaleSettings>(k: K, x: ScaleSettings[K]) => setV((c) => (c ? { ...c, [k]: x } : c));
  const num = (k: "poll_ms" | "stable_ms" | "noise_g" | "min_g", t: string) => set(k, Number(t.replace(/\D/g, "")) || 0);
  const results = find.trim().length >= 2 ? (found.data?.products ?? []).filter((p) => byWeight(p.unit) && !v.pins.includes(p.id)).slice(0, 6) : [];

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!v) return;
    if (v.profile === "custom") { try { new RegExp(v.pattern); } catch { return void toast.error("The line pattern is not valid."); } }
    const { allowed: _a, enabled: _e, ...rest } = v;
    void _a; void _e;
    try { await save.mutateAsync(rest); } catch { return; }
    toast.success("Saved");
  }

  return (
    <div className="max-w-3xl space-y-6" data-testid="scale-settings">
      <Card>
        <CardHeader><CardTitle className="text-base">Weighing scale</CardTitle><CardDescription>Weigh loose items (vegetables, masala, flour, metal) straight into the bill. Works with USB scales and RS-232 scales: both show up as a COM port.</CardDescription></CardHeader>
        <CardContent className="space-y-5">
          <div className="flex items-center justify-between gap-3 rounded-md border p-3">
            <div><Label htmlFor="scon">Use a weighing scale on the billing screen</Label><p className="text-xs text-muted-foreground">Off by default.</p></div>
            <Switch id="scon" checked={data.enabled} disabled={save.isPending} onCheckedChange={(on) => save.mutate({ enabled: on })} />
          </div>
          {!serialSupported() && <p className="rounded-md bg-amber-500/10 p-3 text-sm text-amber-800 dark:text-amber-200" role="status">This browser cannot talk to a scale. Open the billing screen in Chrome or Edge on the computer the scale is plugged into. You can still use the test scale below.</p>}

          <form onSubmit={submit} className="space-y-5">
            <div className="space-y-2">
              <Label>How do you weigh?</Label>
              <RadioGroup value={v.mode} onValueChange={(x) => set("mode", x as ScaleSettings["mode"])} className="grid gap-2 sm:grid-cols-3" aria-label="Weighing mode">
                {([["basket", "Basket", "Put everything in the basket. After each item the new weight is the next item, so you only give it a name."], ["single", "One by one", "Weigh one item, name it, take it off. The next item starts from zero."], ["both", "Both", "The cashier switches between the two on the billing screen."]] as const).map(([id, t, d]) => (
                  <label key={id} htmlFor={`m-${id}`} className="flex cursor-pointer gap-2 rounded-lg border p-3 has-[[data-state=checked]]:border-indigo-500 has-[[data-state=checked]]:bg-indigo-500/5">
                    <RadioGroupItem id={`m-${id}`} value={id} className="mt-1" /><span><span className="block text-sm font-medium">{t}</span><span className="text-xs text-muted-foreground">{d}</span></span>
                  </label>
                ))}
              </RadioGroup>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field id="conn" label="Connection">
                <Select value={v.connection} onValueChange={(x) => set("connection", x as ScaleSettings["connection"])}>
                  <SelectTrigger id="conn"><SelectValue /></SelectTrigger>
                  <SelectContent><SelectItem value="serial">Scale on this computer (USB or RS-232)</SelectItem><SelectItem value="helper">Scale on another PC, via the helper (tablets, phones)</SelectItem><SelectItem value="simulator">Test scale on the screen</SelectItem></SelectContent>
                </Select>
              </Field>
              <Field id="ptype" label="Scale type (how its lines look)">
                <Select value={v.profile} onValueChange={(x) => set("profile", x as ScaleSettings["profile"])}>
                  <SelectTrigger id="ptype"><SelectValue /></SelectTrigger>
                  <SelectContent>{TYPES.map(([id, t]) => <SelectItem key={id} value={id}>{t}</SelectItem>)}</SelectContent>
                </Select>
              </Field>
              {v.profile === "custom" && (
                <div className="sm:col-span-2"><Field id="pat" label="Line pattern (needs a group named weight)">
                  <Input id="pat" value={v.pattern} onChange={(e) => set("pattern", e.target.value)} placeholder="^N\s*(?<stable>[SU])\s*(?<weight>[0-9.]+)\s*(?<unit>kg|g)" className="font-mono text-xs" maxLength={160} />
                  <p className="text-xs text-muted-foreground">Optional groups: <code>unit</code> and <code>stable</code>. Use the test below to check it.</p>
                </Field></div>
              )}
              {v.profile !== "custom" && <p className="text-xs text-muted-foreground sm:col-span-2">Examples this type understands: {SAMPLES[v.profile].map((s) => <code key={s} className="mr-2 rounded bg-muted px-1">{s}</code>)}</p>}
              <Field id="unit" label="Scale shows weight in">
                <Select value={v.unit} onValueChange={(x) => set("unit", x as ScaleSettings["unit"])}>
                  <SelectTrigger id="unit"><SelectValue /></SelectTrigger>
                  <SelectContent><SelectItem value="auto">As the scale says (kg if it does not)</SelectItem><SelectItem value="kg">Kilograms</SelectItem><SelectItem value="g">Grams</SelectItem><SelectItem value="lb">Pounds</SelectItem></SelectContent>
                </Select>
              </Field>
            </div>

            {v.connection === "helper" && (
              <div className="space-y-3 rounded-lg border p-3" data-testid="helper-box">
                <p className="text-sm font-medium">Scale helper</p>
                <p className="text-sm text-muted-foreground">On the PC the scale is plugged into, run the small helper program (in the <code>tools/scale-helper</code> folder, see its README). It reads the COM port and the tablets and phones get the weight from the POS. The port settings below are the ones the helper uses.</p>
                <div className="flex flex-wrap items-center gap-3">
                  <Button type="button" variant="outline" disabled={makeToken.isPending} onClick={async () => { try { setToken((await makeToken.mutateAsync()).token); } catch { /* shown by the hook */ } }}>{data.helper_ready ? "Make a new helper token" : "Make helper token"}</Button>
                  <span className="text-xs text-muted-foreground">{data.helper_ready ? "A token exists. A new one stops the old one." : "No token yet."}</span>
                </div>
                {token && <p className="break-all rounded-md bg-muted p-2 font-mono text-xs" data-testid="helper-token">Copy it now, it is shown only once: <b>{token}</b></p>}
              </div>
            )}
            {v.connection !== "simulator" && (
              <div className="space-y-3 rounded-lg border p-3">
                <p className="text-sm font-medium">Port settings <span className="font-normal text-muted-foreground">· the scale&apos;s manual lists these; 9600, 8, none, 1 is the most common</span></p>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                  <Field id="baud" label="Baud rate"><Select value={String(v.baud)} onValueChange={(x) => set("baud", Number(x))}><SelectTrigger id="baud"><SelectValue /></SelectTrigger><SelectContent>{BAUDS.map((b) => <SelectItem key={b} value={String(b)}>{b}</SelectItem>)}</SelectContent></Select></Field>
                  <Field id="dbits" label="Data bits"><Select value={String(v.data_bits)} onValueChange={(x) => set("data_bits", Number(x))}><SelectTrigger id="dbits"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="8">8</SelectItem><SelectItem value="7">7</SelectItem></SelectContent></Select></Field>
                  <Field id="par" label="Parity"><Select value={v.parity} onValueChange={(x) => set("parity", x as ScaleSettings["parity"])}><SelectTrigger id="par"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="none">None</SelectItem><SelectItem value="even">Even</SelectItem><SelectItem value="odd">Odd</SelectItem></SelectContent></Select></Field>
                  <Field id="sbits" label="Stop bits"><Select value={String(v.stop_bits)} onValueChange={(x) => set("stop_bits", Number(x))}><SelectTrigger id="sbits"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="1">1</SelectItem><SelectItem value="2">2</SelectItem></SelectContent></Select></Field>
                  <Field id="flow" label="Flow control"><Select value={v.flow} onValueChange={(x) => set("flow", x as ScaleSettings["flow"])}><SelectTrigger id="flow"><SelectValue /></SelectTrigger><SelectContent><SelectItem value="none">None</SelectItem><SelectItem value="hardware">Hardware</SelectItem></SelectContent></Select></Field>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field id="cmd" label="Ask-for-weight command (only if the scale stays silent)"><Input id="cmd" value={v.poll_command} onChange={(e) => set("poll_command", e.target.value)} placeholder="for example W\r\n" className="font-mono" maxLength={20} /></Field>
                  <Field id="pms" label="Ask every (ms)"><Input id="pms" inputMode="numeric" value={String(v.poll_ms)} onChange={(e) => num("poll_ms", e.target.value)} disabled={!v.poll_command} /></Field>
                </div>
                <p className="text-xs text-muted-foreground">RS-232 scales need a USB-to-serial adapter on a laptop. A USB scale that appears as a COM port works the same way.</p>
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-3">
              <Field id="stm" label="Steady for (ms)"><Input id="stm" inputMode="numeric" value={String(v.stable_ms)} onChange={(e) => num("stable_ms", e.target.value)} /></Field>
              <Field id="noi" label="Ignore changes under (g)"><Input id="noi" inputMode="numeric" value={String(v.noise_g)} onChange={(e) => num("noise_g", e.target.value)} /></Field>
              <Field id="min" label="Smallest weight to bill (g)"><Input id="min" inputMode="numeric" value={String(v.min_g)} onChange={(e) => num("min_g", e.target.value)} /></Field>
            </div>

            <div className="space-y-2">
              <Label htmlFor="pinfind">Loose items pinned on the billing screen <span className="font-normal text-muted-foreground">({v.pins.length}/12)</span></Label>
              <div className="flex flex-wrap gap-2" data-testid="pins">
                {pins.map((p, i) => p.data && (
                  <Badge key={v.pins[i]} variant="secondary" className="gap-1 py-1 text-sm">{p.data.name}
                    <button type="button" aria-label={`Unpin ${p.data.name}`} onClick={() => set("pins", v.pins.filter((x) => x !== v.pins[i]))}><X className="h-3.5 w-3.5" /></button>
                  </Badge>
                ))}
                {v.pins.length === 0 && <p className="text-sm text-muted-foreground">None yet.</p>}
              </div>
              <Input id="pinfind" value={find} onChange={(e) => setFind(e.target.value)} placeholder="Search a product sold by kg or g…" className="max-w-sm" />
              {results.length > 0 && <ul className="max-w-sm overflow-hidden rounded-md border" data-testid="pin-results">{results.map((p) => <li key={p.id}><button type="button" className="w-full px-3 py-2 text-left text-sm hover:bg-accent" onClick={() => { if (v.pins.length >= 12) return void toast.error("Pin at most 12 items."); set("pins", [...v.pins, p.id]); setFind(""); }}>{p.name}</button></li>)}</ul>}
            </div>

            <div className="flex gap-2"><LoadingButton type="submit" isLoading={save.isPending} loadingText="Saving…">Save scale settings</LoadingButton><Button type="button" variant="ghost" onClick={() => setV(data)}>Undo changes</Button></div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-base">Test the scale</CardTitle><CardDescription>Uses the saved settings above. Save first, then connect.</CardDescription></CardHeader>
        <CardContent><ScaleTestPanel cfg={data} /></CardContent>
      </Card>
    </div>
  );
}
