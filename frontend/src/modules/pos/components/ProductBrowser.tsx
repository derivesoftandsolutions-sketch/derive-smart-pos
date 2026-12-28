"use client";
import { useEffect, useRef, useState } from "react";
import { LayoutGrid, List, ScanLine, Search, Tags, X } from "lucide-react";
import { toast } from "sonner";
import { useDebounced } from "@/hooks/useDebounced";
import { useScanner } from "@/hooks/useScanner";
import { cn } from "@/lib/utils";
import { usePos } from "@/store/pos.store";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useCategories } from "@/modules/catalog/api";
import { usePosOptions } from "@/modules/store/api";
import { POS_LIMIT, useAddToCart, usePosProducts, useScanToCart } from "../api";
import { OptionButton } from "./OptionButton";
import { ProductCard, ProductRow } from "./ProductResults";
import { CameraScanPanel } from "./CameraScanPanel";
import { ScanPanel } from "./ScanPanel";

/** Left side of the billing screen: search, categories, list or picture view, scanner. */
export function ProductBrowser() {
  const options = usePosOptions();
  const categories = useCategories("1");
  const add = useAddToCart();
  const scan = useScanToCart();
  const view = usePos((s) => s.view);
  const setView = usePos((s) => s.setView);
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [scanOpen, setScanOpen] = useState(false);
  const [touch, setTouch] = useState(false);   // phone or tablet: the camera is the scanner; a PC uses a hand scanner
  useEffect(() => setTouch(window.matchMedia("(pointer: coarse)").matches), []);
  const search = useRef<HTMLInputElement>(null);
  const list = usePosProducts(useDebounced(q.trim(), 250), category);

  const scanOn = !!options.data?.pos_scan.enabled;
  const imageOn = !!options.data?.pos_image_view.enabled;
  const shown = imageOn ? view : "list"; // a switched-off picture view always falls back to the list

  // a scanner read a code while nothing was focused: straight to the bill
  useScanner(async (code) => { const r = await scan(code); (r.ok ? toast.success : toast.error)(r.message); }, { enabled: scanOn && !scanOpen });
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName)) { e.preventDefault(); search.current?.focus(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  useEffect(() => { if (!scanOn) setScanOpen(false); }, [scanOn]);

  // Enter in the search box: a scanner that types into it ends with Enter, so try the text as a code first
  async function onSearchEnter(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key !== "Enter" || !scanOn || !/^\S{3,}$/.test(q.trim())) return;
    const r = await scan(q);
    if (r.ok) { toast.success(r.message); setQ(""); }
  }

  const products = list.data?.products ?? [];
  const total = list.data?.total ?? 0;

  return (
    <div className="flex min-h-0 flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[12rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input ref={search} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onSearchEnter} className="h-11 rounded-xl pl-9 pr-9" aria-label="Search products"
            placeholder="Search name, code or brand   ( press / )" />
          {q && <Button size="icon" variant="ghost" className="absolute right-1 top-1/2 h-7 w-7 -translate-y-1/2" aria-label="Clear search" onClick={() => { setQ(""); search.current?.focus(); }}><X className="h-4 w-4" /></Button>}
        </div>
        <OptionButton option={options.data?.pos_scan} variant={scanOpen ? "default" : "outline"} className="h-11 rounded-xl" aria-label="Scan" onClick={() => setScanOpen((o) => !o)}
          offHint="Scanning is turned off in Store Settings" lockedHint="Scanning is not included in your plan">
          <ScanLine className="mr-1.5 h-4 w-4" />Scan
        </OptionButton>
        <div className="inline-flex overflow-hidden rounded-md border" role="group" aria-label="View">
          <OptionButton option={{ allowed: true, enabled: true }} variant={shown === "list" ? "default" : "ghost"} size="icon" className="h-10 w-10 rounded-none" aria-label="List view" onClick={() => setView("list")} offHint="" lockedHint=""><List className="h-4 w-4" /></OptionButton>
          <OptionButton option={options.data?.pos_image_view} variant={shown === "grid" ? "default" : "ghost"} size="icon" className="h-10 w-10 rounded-none" aria-label="Picture view" onClick={() => setView("grid")}
            offHint="Picture view is turned off in Store Settings" lockedHint="Picture view is not included in your plan"><LayoutGrid className="h-4 w-4" /></OptionButton>
        </div>
      </div>

      {scanOpen && scanOn && (touch ? <CameraScanPanel onClose={() => setScanOpen(false)} /> : <ScanPanel onClose={() => setScanOpen(false)} />)}

      <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="tablist" aria-label="Categories">
        {[{ id: "", name: "All" }, ...(categories.data ?? [])].map((c) => (
          <button key={c.id || "all"} type="button" role="tab" aria-selected={category === c.id} onClick={() => setCategory(c.id)}
            className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-sm transition-colors", category === c.id ? "border-indigo-600 bg-indigo-600 text-white shadow-sm" : "bg-card hover:bg-accent")}>{!c.id && <Tags className="h-3.5 w-3.5" />}{c.name}</button>
        ))}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto pr-1 lg:max-h-[calc(100vh-15rem)]" data-testid="results">
        {list.isLoading ? (
          <div className="space-y-2">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-14 w-full" />)}</div>
        ) : products.length === 0 ? (
          <div className="py-16 text-center text-muted-foreground"><p className="text-lg">No products found</p><p className="text-sm">{q ? "Try a different word or clear the search." : "Add products on the Products page."}</p></div>
        ) : shown === "grid" ? (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">{products.map((p) => <ProductCard key={p.id} p={p} onAdd={(x) => add(x)} />)}</div>
        ) : (
          <div className="space-y-2">{products.map((p) => <ProductRow key={p.id} p={p} onAdd={(x) => add(x)} />)}</div>
        )}
        {total > POS_LIMIT && <p className="py-3 text-center text-xs text-muted-foreground">Showing {POS_LIMIT} of {total}. Search to narrow it down.</p>}
      </div>
    </div>
  );
}
