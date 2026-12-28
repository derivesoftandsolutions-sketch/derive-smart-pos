import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, api, get, patch, post } from "@/lib/api";

export interface Customer {
  id: string; name: string; phone: string; email: string; address: string; gstin: string; state_code: string; note: string; credit_limit_paise: number; balance_paise: number; is_active: boolean; created_at: string;
}
export interface Entry { id: number; kind: "sale" | "sale_cancel" | "sale_return" | "payment" | "adjust" | "wallet_use" | "wallet_back" | "return_cred"; amount_paise: number; method: string; invoice_id: string | null; ref: string; note: string; by: string; at: string }
export interface CustomerList { customers: Customer[]; total: number; total_due_paise: number }
export interface Account { customer: Customer; entries: Entry[] }
export interface CustomerFilters { q: string; due: boolean; limit?: number; offset?: number }

export const CUSTOMER_PAGE = 25;
const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
export const isLocked = (e: unknown) => e instanceof ApiError && e.code === "FEATURE_LOCKED";

export function useCustomers(f: CustomerFilters, enabled = true) {
  const params = new URLSearchParams({ q: f.q, limit: String(f.limit ?? CUSTOMER_PAGE), offset: String(f.offset ?? 0) });
  if (f.due) params.set("due", "1");
  return useQuery({ queryKey: ["customers", f], enabled, retry: false, placeholderData: keepPreviousData, queryFn: () => get<CustomerList>(`/customers/?${params}`) });
}

export function useAccount(id?: string) {
  return useQuery({ queryKey: ["customer", id], enabled: !!id, queryFn: () => get<Account>(`/customers/${id}/`) });
}

function useRefresh() {
  const qc = useQueryClient();
  return () => { qc.invalidateQueries({ queryKey: ["customers"] }); qc.invalidateQueries({ queryKey: ["customer"] }); };
}

export function useCreateCustomer() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Partial<Customer>) => post<{ customer: Customer }>("/customers/", b), onSuccess: refresh, onError: fail });
}

export function useUpdateCustomer(id: string) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Partial<Customer>) => patch<Account>(`/customers/${id}/`, b), onSuccess: refresh, onError: fail });
}

export function usePayment(id: string) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (b: { amount_paise: number; method: string; note: string }) => post<Account>(`/customers/payment/${id}/`, b),
    onSuccess: () => { refresh(); toast.success("Payment saved"); }, onError: fail,
  });
}

export function useAdjust(id: string) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (b: { amount_paise: number; note: string }) => api<Account>("POST", `/customers/adjust/${id}/`, b),
    onSuccess: () => { refresh(); toast.success("Correction saved"); }, onError: fail,
  });
}
