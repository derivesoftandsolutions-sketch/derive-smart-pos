import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch } from "@/lib/api";

export interface Store {
  name: string; code_prefix: string; address: string; city: string; state_code: string; state_name: string; pincode: string; phone: string; email: string;
  gstin: string; upi_id: string; business_type: "reseller" | "manufacturer"; footer: string; terms: string; complete: boolean;
}
export interface GstState { code: string; name: string }

export function useStore() {
  return useQuery({ queryKey: ["store"], queryFn: async () => (await get<{ store: Store }>("/store/")).store });
}

export function useGstStates() {
  return useQuery({ queryKey: ["store", "states"], staleTime: Infinity, queryFn: async () => (await get<{ states: GstState[] }>("/store/states/")).states });
}

export function useSaveStore() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<Store>) => patch<{ store: Store }>("/store/", body),
    onSuccess: (r) => { qc.setQueryData(["store"], r.store); qc.invalidateQueries({ queryKey: ["catalog-settings"] }); qc.invalidateQueries({ queryKey: ["sales-settings"] }); },
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Something went wrong."),
  });
}

export interface PosOption { allowed: boolean; enabled: boolean }
export type PosOptions = Record<"pos_scan" | "pos_image_view", PosOption>;

/** The billing-screen options: what the shop chose, and whether the plan allows each one. */
export function usePosOptions() {
  return useQuery({ queryKey: ["store", "pos-options"], queryFn: async () => (await get<{ options: PosOptions }>("/store/pos-options/")).options });
}

export function useSavePosOptions() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<Record<keyof PosOptions, boolean>>) => patch<{ options: PosOptions }>("/store/pos-options/", body),
    onSuccess: (r) => qc.setQueryData(["store", "pos-options"], r.options),
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Something went wrong."),
  });
}

/** Reseller buys goods and sells them; a manufacturer makes them. The words for the cost change, the idea does not. */
export function useBusiness() {
  const type = useStore().data?.business_type ?? "reseller";
  const maker = type === "manufacturer";
  return { type, maker, costLabel: maker ? "Production cost" : "Purchase price", costWord: maker ? "production cost" : "purchase price" };
}
