import { useQuery } from "@tanstack/react-query";
import { get } from "@/lib/api";

export type LedgerGroup = "day" | "product" | "cashier" | "counter" | "payment";
export interface LedgerRow {
  date?: string; name?: string; code?: string; qty_milli?: number; bills?: number; cancelled?: number;
  discount_paise?: number; tax_paise?: number; total_paise: number; profit_paise?: number; unknown_lines?: number;
  cashier_id?: string; counter_id?: string; method?: string; share_bp?: number; cash_paise?: number; upi_paise?: number; card_paise?: number; credit_paise?: number;
}
export interface Ledger {
  from: string; to: string; group: LedgerGroup; rows: LedgerRow[]; by_pay: Record<"cash" | "upi" | "card" | "credit" | "wallet" | "giftcard", number>;
  totals: { total_paise: number; bills: number; cancelled: number; discount_paise: number; tax_paise: number; profit_paise?: number; unknown_lines?: number; net_profit_paise?: number; net_total_paise?: number; sales_paise?: number; cost_paise?: number };
  returns?: { count: number; total_paise: number; tax_paise: number; refund_paise: number; dues_paise: number; profit_paise?: number };
  targets?: Targets;
  expenses?: { items: { key: string; label: string; amount_paise: number }[]; total_paise: number; purchase_paise: number };
}

export interface Target { key: string; name: string; amount_paise: number; achieved_paise: number; short_paise: number; covered: boolean }
export interface Targets { items: Target[]; total_paise: number; achieved_paise: number; left_paise: number }

export const ledgerQuery = (from: string, to: string, group: LedgerGroup) => `from=${from}&to=${to}&group=${group}`;

export function useLedger(from: string, to: string, group: LedgerGroup, enabled = true) {
  return useQuery({ queryKey: ["ledger", from, to, group], retry: false, enabled, queryFn: () => get<Ledger>(`/reports/ledger/?${ledgerQuery(from, to, group)}`) });
}

export interface StockRow { name: string; code: string; category: string; unit: string; stock_milli: number; reorder_milli: number; low: boolean; cost_paise?: number | null; value_paise?: number | null }
export interface StockReport { rows: StockRow[]; totals: { items: number; low: number; value_paise?: number; no_cost?: number } }
export type PurchaseGroup = "day" | "supplier" | "item";
export interface PurchaseRow { date?: string; name?: string; count?: number; total_paise: number; paid_paise?: number; due_paise?: number; qty_milli?: number; avg_cost_paise?: number }
export interface PurchaseReport { from: string; to: string; group: PurchaseGroup; rows: PurchaseRow[]; totals: { count: number; total_paise: number; paid_paise: number; due_paise: number } }
export interface DayExpenseRow { date: string; fixed_paise: number; unit_paise: number; total_paise: number; sales_paise: number }
export interface DayExpenses { from: string; to: string; rows: DayExpenseRow[]; totals: { total_paise: number; fixed_paise: number; unit_paise: number; sales_paise: number; items: { label: string; amount_paise: number }[] } }

export const useStockReport = (low: boolean) => useQuery({ queryKey: ["report-stock", low], retry: false, queryFn: () => get<StockReport>(`/reports/stock/?low=${low ? 1 : 0}`) });
export const usePurchaseReport = (from: string, to: string, group: PurchaseGroup) =>
  useQuery({ queryKey: ["report-purchases", from, to, group], retry: false, queryFn: () => get<PurchaseReport>(`/reports/purchases/?from=${from}&to=${to}&group=${group}`) });
export const useDayExpenses = (from: string, to: string) =>
  useQuery({ queryKey: ["report-expenses-day", from, to], retry: false, queryFn: () => get<DayExpenses>(`/reports/expenses/?from=${from}&to=${to}`) });

export interface DayEndShift { id: string; user_name: string; status: "open" | "closed"; opened_at: string; closed_at: string | null; opening_paise: number; expected_paise: number | null; counted_paise: number | null; difference_paise: number | null; verdict: "exact" | "short" | "extra" | null; close_note: string }
export interface DayEnd {
  date: string; bills: number; cancelled: number; sales_paise: number; discount_paise: number; tax_paise: number; net_sales_paise: number;
  by_pay: { cash: number; upi: number; card: number; credit: number; wallet: number; giftcard: number };
  returns: { count: number; total_paise: number; refund_paise: number; dues_paise: number } | null;
  profit_paise?: number | null; expenses_paise?: number | null;
  shifts: { rows: DayEndShift[]; open: number; short_paise: number; extra_paise: number; expected_paise: number; counted_paise: number } | null;
}
export const useDayEnd = (date: string) => useQuery({ queryKey: ["reports", "day-end", date], queryFn: () => get<DayEnd>(`/reports/day-end/?date=${date}`), retry: false });

export interface ReorderRow { product_id: string; name: string; unit: string; stock_milli: number; suggest_milli: number; sold_30d_milli: number; cost_paise?: number | null; estimate_paise?: number | null }
export interface ReorderGroup { supplier: string; supplier_id: string; rows: ReorderRow[]; estimate_paise: number }
export interface Reorder { groups: ReorderGroup[]; totals: { items: number; suppliers: number; estimate_paise?: number } }
export const useReorder = () => useQuery({ queryKey: ["reports", "reorder"], queryFn: () => get<Reorder>("/reports/reorder/"), retry: false });
