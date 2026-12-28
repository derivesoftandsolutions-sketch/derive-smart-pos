"use client";
import { motion } from "framer-motion";
import { Package, Plus } from "lucide-react";
import { tap } from "@/lib/motion";
import { cn, rupees } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import type { Product } from "@/types";

const Stock = ({ p }: { p: Product }) =>
  !p.track_stock ? null : p.out_of_stock ? <Badge variant="destructive">Out</Badge> : p.low_stock ? <Badge variant="secondary">Low · {p.stock} {p.unit}</Badge> : <span className="text-xs text-muted-foreground">{p.stock} {p.unit}</span>;

const Price = ({ p }: { p: Product }) => (
  <div className="text-right leading-tight">
    <div className="font-semibold">{rupees(p.price_paise)}</div>
    {p.discount_bp > 0 && <div className="text-[11px] text-muted-foreground"><s>{rupees(p.mrp_paise ?? 0)}</s> · {p.discount_bp / 100}% off</div>}
  </div>
);

export function ProductRow({ p, onAdd }: { p: Product; onAdd: (p: Product) => void }) {
  return (
    <button type="button" onClick={() => onAdd(p)} data-testid="product-row" aria-label={`Add ${p.name}`}
      className={cn("flex w-full items-center gap-3 rounded-xl border bg-card px-3 py-2 text-left shadow-sm transition-colors hover:border-indigo-500/50 hover:bg-accent", p.out_of_stock && p.track_stock && "opacity-60")}>
      <span className="flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
        {p.image_url /* eslint-disable-next-line @next/next/no-img-element */ ? <img src={p.image_url} alt="" className="h-full w-full object-cover" loading="lazy" /> : <Package className="h-5 w-5" />}
      </span>
      <div className="min-w-0 flex-1">
        <div className="truncate font-medium">{p.name}</div>
        <div className="truncate text-xs text-muted-foreground">{[p.code, p.brand_name, p.category_name].filter(Boolean).join(" · ") || "No code"}</div>
      </div>
      <Stock p={p} />
      <Price p={p} />
      <span className="flex h-9 w-9 items-center justify-center rounded-full bg-indigo-600 text-white shadow-sm"><Plus className="h-4 w-4" /></span>
    </button>
  );
}

export function ProductCard({ p, onAdd }: { p: Product; onAdd: (p: Product) => void }) {
  return (
    <motion.button type="button" {...tap} whileHover={{ scale: 1.02 }} onClick={() => onAdd(p)} data-testid="product-card" aria-label={`Add ${p.name}`}
      className={cn("group flex flex-col overflow-hidden rounded-xl border bg-card text-left shadow-sm transition-colors hover:border-primary/50", p.out_of_stock && p.track_stock && "opacity-60")}>
      <div className="relative aspect-[4/3] w-full bg-muted">
        {p.image_url
          // eslint-disable-next-line @next/next/no-img-element
          ? <img src={p.image_url} alt="" className="h-full w-full object-cover" loading="lazy" />
          : <div className="flex h-full items-center justify-center bg-gradient-to-br from-indigo-500/10 to-violet-500/10 text-indigo-500/60"><Package className="h-10 w-10" /></div>}
        {p.discount_bp > 0 && <Badge className="absolute left-2 top-2">{p.discount_bp / 100}% off</Badge>}
      </div>
      <div className="flex flex-1 flex-col gap-1 p-3">
        <div className="line-clamp-2 min-h-[2.5rem] text-sm font-medium leading-tight">{p.name}</div>
        <div className="flex items-baseline gap-2"><span className="font-semibold">{rupees(p.price_paise)}</span>{p.discount_bp > 0 && <s className="text-[11px] text-muted-foreground">{rupees(p.mrp_paise ?? 0)}</s>}</div>
        <div className="mt-auto pt-1"><Stock p={p} /></div>
      </div>
    </motion.button>
  );
}
