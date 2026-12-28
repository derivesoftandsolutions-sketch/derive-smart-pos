import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export interface OilSettings { allowed: boolean; enabled: boolean; loose_sale: boolean }
export interface BatchProduct { id: string; name: string; unit?: string }
export interface Batch {
  id: string; number: string; state: "active" | "cancelled"; vendor_name: string; note: string;
  seed: BatchProduct; oil: BatchProduct; cake: BatchProduct | null;
  seed_milli: number; seed_cost_paise: number; oil_milli: number; cake_milli: number; cake_rate_paise: number;
  yield_bp: number; cake_value_paise: number; oil_cost_paise: number; oil_unit_paise: number; seed_per_unit_milli: number; wastage_milli: number;
  by: string; at: string; cancelled_at: string | null;
}
export interface BatchInput {
  seed_product_id: string; oil_product_id: string; cake_product_id?: string; vendor_name: string; seed_milli: number; seed_cost_paise: number;
  oil_milli: number; cake_milli: number; cake_rate_paise: number; note: string;
}

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
const refresh = (qc: ReturnType<typeof useQueryClient>) => { for (const k of ["oil-batches", "oil-settings", "products"]) qc.invalidateQueries({ queryKey: [k] }); };

export function useOilSettings(enabled = true) {
  return useQuery({ queryKey: ["oil-settings"], enabled, retry: false, queryFn: () => get<OilSettings>("/oilmill/settings/") });
}
export function useSaveOilSettings() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: Partial<OilSettings>) => patch<OilSettings>("/oilmill/settings/", b), onSuccess: () => refresh(qc), onError: fail });
}
export function useBatches(q: string, state: string, enabled = true) {
  return useQuery({ queryKey: ["oil-batches", q, state], enabled, retry: false, queryFn: () => get<{ total: number; items: Batch[] }>(`/oilmill/batches/?q=${encodeURIComponent(q)}&state=${state}`) });
}
export function useCreateBatch() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: BatchInput) => post<{ batch: Batch }>("/oilmill/batches/", b), onSuccess: () => refresh(qc), onError: fail });
}
export function useCancelBatch() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (id: string) => post<{ batch: Batch }>(`/oilmill/batches/${id}/cancel/`, {}), onSuccess: () => refresh(qc), onError: fail });
}

/** kg / litres as typed ("12.5") to milli-units; null when it is not a quantity. */
export function toMilli(text: string): number | null {
  const t = text.trim();
  if (!/^\d+(\.\d{1,3})?$/.test(t)) return null;
  return Math.round(Number(t) * 1000);
}
export const showQty = (milli: number) => (milli / 1000).toLocaleString("en-IN", { maximumFractionDigits: 3 });
