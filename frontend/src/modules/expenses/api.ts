import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, api } from "@/lib/api";

export const FIXED = [
  { key: "rent", label: "Shop rent" }, { key: "electricity", label: "Electricity (monthly bill)" },
  { key: "labor", label: "Labor charges" }, { key: "transport", label: "Transport charges" }, { key: "water", label: "Water charges" },
] as const;
export type FixedKey = (typeof FIXED)[number]["key"];

export interface ExpenseSheet {
  rent: number; electricity: number; labor: number; transport: number; water: number;
  custom: { name: string; amount_paise: number }[];
  unit_rates: { category_id: string; name: string; rate_paise: number }[];
  targets: { source: string; name: string; amount_paise: number }[];   // source: a fixed key, "custom:<name>", or "own"
}
export interface ExpenseState { month: string; sheet: ExpenseSheet; source_month: string | null; saved: boolean }

export function useExpenses(month: string) {
  return useQuery({ queryKey: ["expenses", month], retry: false, queryFn: () => get<ExpenseState>(`/expenses/?month=${month}`) });
}

export function useSaveExpenses() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { month: string; sheet: ExpenseSheet }) => api<ExpenseState>("PUT", "/expenses/", v),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["expenses"] }); qc.invalidateQueries({ queryKey: ["ledger"] }); },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Something went wrong."),
  });
}
