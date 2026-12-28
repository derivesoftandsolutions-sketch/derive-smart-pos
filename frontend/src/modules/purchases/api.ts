import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export interface Supplier {
  id: string; name: string; phone: string; address: string; gstin: string; note: string; balance_paise: number; is_active: boolean; created_at: string;
}
export interface Entry { id: number; kind: "purchase" | "purchase_cancel" | "payment" | "adjust"; amount_paise: number; method: string; purchase_id: string | null; ref: string; note: string; by: string; at: string }
export interface SupplierList { suppliers: Supplier[]; total: number; total_due_paise: number }
export interface Account { supplier: Supplier; entries: Entry[] }
export interface PurchaseLine { product_id: string; name: string; unit: string; qty: string; cost_paise: number; total_paise: number; hsn?: string; tax_bp?: number; tax_inclusive?: boolean; tax_paise?: number }
export interface Purchase {
  id: string; number: string; kind: "purchase" | "production"; supplier_id: string | null; supplier_name: string; bill_no: string; date: string; total_paise: number; paid_paise: number; due_paise: number;
  method: string; note: string; status: "active" | "cancelled"; cancel_reason: string; created_by: string; created_at: string; lines?: PurchaseLine[]; supplier_gstin?: string; tax_paise?: number;
}
export interface NewPurchase {
  supplier_id?: string; bill_no: string; date: string; note: string; paid: string; method: string; update_cost: boolean; cost_includes_gst?: boolean;
  lines: { product_id: string; qty: string; cost: string; tax_bp?: number; hsn?: string }[];
}

export const PAGE = 25;
const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
export const isLocked = (e: unknown) => e instanceof ApiError && e.code === "FEATURE_LOCKED";

export function useSuppliers(q: string, due: boolean, offset = 0, limit = PAGE, enabled = true) {
  const params = new URLSearchParams({ q, limit: String(limit), offset: String(offset) });
  if (due) params.set("due", "1");
  return useQuery({ queryKey: ["suppliers", q, due, offset, limit], enabled, retry: false, placeholderData: keepPreviousData, queryFn: () => get<SupplierList>(`/purchases/suppliers/?${params}`) });
}

export function useAccount(id?: string) {
  return useQuery({ queryKey: ["supplier", id], enabled: !!id, queryFn: () => get<Account>(`/purchases/suppliers/${id}/`) });
}

export function usePurchases(q: string, offset = 0) {
  const params = new URLSearchParams({ q, limit: String(PAGE), offset: String(offset) });
  return useQuery({ queryKey: ["purchases", q, offset], retry: false, placeholderData: keepPreviousData, queryFn: () => get<{ purchases: Purchase[]; total: number }>(`/purchases/?${params}`) });
}

export function usePurchase(id?: string) {
  return useQuery({ queryKey: ["purchase", id], enabled: !!id, queryFn: async () => (await get<{ purchase: Purchase }>(`/purchases/${id}/`)).purchase });
}

function useRefresh() {
  const qc = useQueryClient();
  return () => { for (const k of ["suppliers", "supplier", "purchases", "purchase", "products"]) qc.invalidateQueries({ queryKey: [k] }); };
}

export function useCreateSupplier() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Partial<Supplier>) => post<{ supplier: Supplier }>("/purchases/suppliers/", b), onSuccess: refresh, onError: fail });
}

export function useUpdateSupplier(id: string) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Partial<Supplier>) => patch<Account>(`/purchases/suppliers/${id}/`, b), onSuccess: refresh, onError: fail });
}

export function usePay(id: string) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (b: { amount_paise: number; method: string; note: string }) => post<Account>(`/purchases/suppliers/${id}/payment/`, b),
    onSuccess: () => { refresh(); toast.success("Payment saved"); }, onError: fail,
  });
}

export function useAdjust(id: string) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (b: { amount_paise: number; note: string }) => post<Account>(`/purchases/suppliers/${id}/adjust/`, b),
    onSuccess: () => { refresh(); toast.success("Correction saved"); }, onError: fail,
  });
}

export function useCreatePurchase(kind: "purchase" | "production" = "purchase") {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: NewPurchase) => post<{ purchase: Purchase }>(kind === "production" ? "/purchases/production/" : "/purchases/", b), onSuccess: refresh, onError: fail });
}

export function useCancelPurchase(id: string) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (reason: string) => post<{ purchase: Purchase }>(`/purchases/${id}/cancel/`, { reason }),
    onSuccess: () => { refresh(); toast.success("Purchase cancelled and stock taken back"); }, onError: fail,
  });
}
