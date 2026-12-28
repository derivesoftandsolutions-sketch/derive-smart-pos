import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export type ShopState = "new" | "active" | "expiring" | "grace" | "expired" | "suspended";
export interface Shop {
  id: string; name: string; owner_name: string; phone: string; email: string; city: string; note: string; state: ShopState; plan: string; plan_code: string;
  starts_on: string | null; ends_on: string | null; days_left: number | null; suspended: boolean; archived: boolean; activation_key: string; bound: boolean;
  last_seen_at: string | null; app_version: string; stats: { bills_30d?: number; users?: number; products?: number; last_bill?: string }; created_at: string; paid_paise: number;
}
export interface Sub { id: number; plan: string; starts_on: string; ends_on: string; cancelled: boolean; note: string; extra_features: string[] }
export interface Pay { id: number; amount_paise: number; method: string; reference: string; paid_on: string; note: string; recorded_by: string }
export interface ShopDetail extends Shop { subscriptions: Sub[]; payments: Pay[]; features: string[]; notices: { id: number; title: string; delivered_at: string | null; read_at: string | null }[] }
export interface Plan { id: number; code: string; name: string; price_paise: number; months: number; features: string[]; is_active: boolean; shops: number }
export interface Stats {
  shops: number; by_state: Record<ShopState, number>; paying: number; expiring_30: number; never_connected: number; not_seen_7d: number;
  revenue: { month_paise: number; year_paise: number; all_paise: number }; plans: { plan: string; shops: number }[];
  months: { month: string; new_shops: number; revenue_paise: number }[]; busiest: { id: string; name: string; bills_30d: number }[];
}
export interface Notice { id: number; title: string; body: string; kind: string; audience: string; audience_value: string; expires_on: string | null; ended: boolean; created_at: string; created_by: string; targets: number; delivered: number; read: number }
export interface ConsoleSettings { grace_days: number; public_key: string; features: { key: string; label: string }[] }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
const KEYS = ["console-shops", "console-shop", "console-stats", "console-plans", "console-notices", "console-settings"];
const useRefresh = () => { const qc = useQueryClient(); return () => KEYS.forEach((k) => qc.invalidateQueries({ queryKey: [k] })); };

/** True only on the developer's own server: the page and the menu entry hide themselves everywhere else. */
export function useConsoleMode() {
  return useQuery({ queryKey: ["console-mode"], retry: false, staleTime: Infinity, queryFn: () => get<{ console: boolean }>("/console/mode/") });
}
export const useStats = () => useQuery({ queryKey: ["console-stats"], retry: false, queryFn: () => get<Stats>("/console/stats/") });
export const useConsoleSettings = () => useQuery({ queryKey: ["console-settings"], queryFn: () => get<ConsoleSettings>("/console/settings/") });
export const usePlans = () => useQuery({ queryKey: ["console-plans"], queryFn: async () => (await get<{ plans: Plan[] }>("/console/plans/")).plans });
export function useShops(q: string, state: string, archived: boolean) {
  return useQuery({ queryKey: ["console-shops", q, state, archived], queryFn: async () => (await get<{ shops: Shop[] }>(`/console/shops/?q=${encodeURIComponent(q)}&state=${state}&archived=${archived ? 1 : 0}`)).shops });
}
export const useShop = (id: string | null) => useQuery({ queryKey: ["console-shop", id], enabled: !!id, queryFn: async () => (await get<{ shop: ShopDetail }>(`/console/shops/${id}/`)).shop });
export const useNotices = () => useQuery({ queryKey: ["console-notices"], queryFn: async () => (await get<{ notices: Notice[] }>("/console/notices/")).notices });
export const fetchSuggestion = (id: string) => get<{ title: string; body: string; kind: string }>(`/console/shops/${id}/suggest/`);

export function useSaveSettings() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: { grace_days: number }) => patch<ConsoleSettings>("/console/settings/", b), onSuccess: refresh, onError: fail });
}
export function useCreatePlan() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Partial<Plan> & { code: string }) => post("/console/plans/", b), onSuccess: refresh, onError: fail });
}
export function useUpdatePlan() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (v: { id: number; body: Partial<Plan> }) => patch(`/console/plans/${v.id}/`, v.body), onSuccess: refresh, onError: fail });
}
export function useCreateShop() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Partial<Shop>) => post<{ shop: ShopDetail }>("/console/shops/", b), onSuccess: refresh, onError: fail });
}
export function useUpdateShop() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (v: { id: string; body: Partial<Shop> }) => patch(`/console/shops/${v.id}/`, v.body), onSuccess: refresh, onError: fail });
}
export function useShopAction(id: string, action: "suspend" | "resume" | "unbind") {
  const refresh = useRefresh();
  return useMutation({ mutationFn: () => post(`/console/shops/${id}/${action}/`), onSuccess: refresh, onError: fail });
}
export function useSubscribe(id: string) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Record<string, unknown>) => post(`/console/shops/${id}/subscribe/`, b), onSuccess: refresh, onError: fail });
}
export function useRecordPayment(id: string) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Record<string, unknown>) => post(`/console/shops/${id}/payment/`, b), onSuccess: refresh, onError: fail });
}
export function useCancelSub(id: string) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (sub: number) => post(`/console/shops/${id}/subscriptions/${sub}/cancel/`), onSuccess: refresh, onError: fail });
}
export function useSendNotice() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Record<string, unknown>) => post("/console/notices/", b), onSuccess: refresh, onError: fail });
}
export function useEndNotice() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (id: number) => post(`/console/notices/${id}/end/`), onSuccess: refresh, onError: fail });
}
