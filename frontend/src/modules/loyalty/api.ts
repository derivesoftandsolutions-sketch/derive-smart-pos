import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export interface LoyaltySettings { enabled: boolean; allowed: boolean; earn_per_100: number; point_value_paise: number; min_redeem: number; max_redeem_bp: number }
export interface PointsEntry { id: number; kind: "earn" | "redeem" | "earn_cancel" | "redeem_cancel" | "adjust"; points: number; ref: string; note: string; by: string; at: string }
export interface PointsAccount { balance: number; entries: PointsEntry[] }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export function useLoyaltySettings(enabled = true) {
  return useQuery({ queryKey: ["loyalty-settings"], enabled, retry: false, queryFn: () => get<LoyaltySettings>("/loyalty/settings/") });
}
export function useSaveLoyaltySettings() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: Partial<LoyaltySettings>) => patch<LoyaltySettings>("/loyalty/settings/", b), onSuccess: () => qc.invalidateQueries({ queryKey: ["loyalty-settings"] }), onError: fail });
}
export function usePoints(customerId: string | undefined, enabled = true) {
  return useQuery({ queryKey: ["loyalty-points", customerId], enabled: enabled && !!customerId, retry: false, queryFn: () => get<PointsAccount>(`/loyalty/customers/${customerId}/`) });
}
export function useAdjustPoints(customerId: string) {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: { points: number; note: string }) => post(`/loyalty/customers/${customerId}/adjust/`, b), onSuccess: () => qc.invalidateQueries({ queryKey: ["loyalty-points", customerId] }), onError: fail });
}
