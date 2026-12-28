"use client";
import { useEffect, useState } from "react";
import { Scale } from "lucide-react";
import { cn } from "@/lib/utils";
import { EMPTY, listen, type DisplayState } from "../channel";

/** What the customer sees: the weight on the scale, the items as they are added, and the total. Big and plain, for a screen facing the customer. */
export function CustomerDisplay() {
  const [s, setS] = useState<DisplayState>(EMPTY);
  const [heard, setHeard] = useState(false);
  useEffect(() => listen((x) => { setS(x); setHeard(true); }), []);
  const waiting = !heard;

  if (s.thanks) {
    return (
      <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-gradient-to-br from-emerald-500 to-teal-600 p-8 text-center text-white" data-testid="cd-thanks">
        <p className="text-6xl font-bold">Thank you!</p>
        <p className="text-3xl">You paid {s.thanks}</p>
        {s.shop && <p className="text-xl opacity-80">{s.shop}</p>}
      </main>
    );
  }
  if (s.lines.length === 0) {
    return (
      <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-gradient-to-br from-indigo-600 to-violet-700 p-8 text-center text-white" data-testid="cd-idle">
        <p className="text-5xl font-bold">{s.shop || "Welcome"}</p>
        {s.weight ? (
          <div className="rounded-3xl bg-white/10 px-12 py-8"><Scale className="mx-auto mb-2 h-10 w-10" /><p className="text-7xl font-bold tabular-nums" data-testid="cd-weight">{s.weight.text}</p></div>
        ) : <p className="text-2xl opacity-80">{waiting ? "Waiting for the billing screen…" : "Welcome"}</p>}
      </main>
    );
  }
  return (
    <main className="flex min-h-screen flex-col bg-background p-6 text-foreground" data-testid="cd-bill">
      <header className="mb-4 flex items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold">{s.shop || "Your bill"}</h1>
        {s.weight && (
          <div className="flex items-center gap-3 rounded-2xl bg-indigo-500/10 px-5 py-2"><Scale className="h-6 w-6 text-indigo-600" />
            <span className="text-4xl font-bold tabular-nums" data-testid="cd-weight">{s.weight.text}</span>
            <span className={cn("h-3 w-3 rounded-full", s.weight.stable ? "bg-emerald-500" : "animate-pulse bg-amber-500")} />
          </div>
        )}
      </header>
      <ul className="flex-1 divide-y overflow-y-auto rounded-2xl border bg-card" data-testid="cd-lines">
        {s.lines.map((l, i) => (
          <li key={`${l.name}-${i}`} className="flex items-baseline justify-between gap-4 px-5 py-4">
            <span className="min-w-0"><span className="block truncate text-2xl font-medium">{l.name}</span><span className="text-lg text-muted-foreground">{l.qty}</span></span>
            <span className="text-2xl font-semibold tabular-nums">{l.amount}</span>
          </li>
        ))}
      </ul>
      <footer className="mt-4 rounded-2xl bg-indigo-600 px-6 py-5 text-white">
        {s.discount && <p className="flex justify-between text-xl opacity-90"><span>You saved</span><span>{s.discount}</span></p>}
        <p className="flex items-baseline justify-between text-5xl font-bold"><span>Total</span><span className="tabular-nums" data-testid="cd-total">{s.total}</span></p>
      </footer>
    </main>
  );
}
