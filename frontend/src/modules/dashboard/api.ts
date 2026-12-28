import { useQuery } from "@tanstack/react-query";
import { get } from "@/lib/api";
import type { Invoice } from "@/modules/sales/types";
import type { Product } from "@/types";

export interface Summary {
  today: { date: string; total_paise: number; bills: number; tax_paise: number; discount_paise: number; cancelled: number;
    by_pay: Record<"cash" | "upi" | "card" | "credit" | "wallet" | "giftcard", number>; profit_paise?: number; profit_unknown_lines?: number };
  week: { date: string; total_paise: number }[];
  best_sellers: { name: string; qty_milli: number; total_paise: number }[];
  recent: Invoice[];
}

export function useSummary() {
  return useQuery({ queryKey: ["summary"], refetchInterval: 60_000, queryFn: () => get<Summary>("/sales/summary/") });
}

export function useLowStock(enabled: boolean) {
  return useQuery({ queryKey: ["products", "low-list"], enabled, queryFn: () => get<{ total: number; products: Product[] }>("/catalog/products/?low=1&limit=6") });
}
