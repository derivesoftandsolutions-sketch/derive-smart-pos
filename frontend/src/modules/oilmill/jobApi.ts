import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export interface Rate { id: string; seed: { id: string; name: string }; rate_paise: number; service: { id: string; name: string } | null; is_active: boolean }
export interface Job {
  id: string; number: string; state: "received" | "pressed" | "delivered" | "cancelled"; customer_name: string; customer_phone: string; seed: { id: string; name: string };
  seed_milli: number; oil_milli: number | null; cake_milli: number | null; yield_bp: number | null; rate_paise: number; charge_paise: number; bill_ref: string; note: string;
  service_product_id: string | null; by: string; at: string; pressed_at: string | null; delivered_at: string | null;
}
const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export const useRates = () => useQuery({ queryKey: ["oil-rates"], retry: false, queryFn: () => get<{ items: Rate[] }>("/oilmill/rates/") });
export function useRateAction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (a: { id?: string; body: Record<string, unknown> }) => a.id ? patch<{ rate: Rate }>(`/oilmill/rates/${a.id}/`, a.body) : post<{ rate: Rate }>("/oilmill/rates/", a.body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["oil-rates"] }), onError: fail,
  });
}
export const useJobs = (state: string, q: string) => useQuery({ queryKey: ["oil-jobs", state, q], retry: false, queryFn: () => get<{ total: number; items: Job[] }>(`/oilmill/jobs/?state=${state}&q=${encodeURIComponent(q)}`) });
export function useJobAction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (a: { id?: string; step?: "press" | "deliver" | "cancel"; body?: Record<string, unknown> }) =>
      a.id ? post<{ job: Job }>(`/oilmill/jobs/${a.id}/${a.step}/`, a.body ?? {}) : post<{ job: Job }>("/oilmill/jobs/", a.body ?? {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["oil-jobs"] }), onError: fail,
  });
}
