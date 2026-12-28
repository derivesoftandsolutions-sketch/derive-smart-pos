import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, api, get, patch, post } from "@/lib/api";

export interface GiftSettings { allowed: boolean; enabled: boolean; validity_months: number }
export type GiftState = "active" | "empty" | "expired" | "void";
export interface GiftCard {
  id: string; code: string; show_code: string; initial_paise: number; balance_paise: number; state: GiftState; expires_on: string | null;
  buyer_name: string; buyer_phone: string; note: string; issued_by: string; issued_at: string;
}
export interface GiftEntry { id: number; kind: "issue" | "use" | "restore" | "give_back" | "adjust" | "void"; amount_paise: number; method: string; invoice_id: string | null; ref: string; note: string; by: string; at: string }
export interface GiftList { cards: GiftCard[]; total: number; outstanding_paise: number }
export interface GiftDetail { card: GiftCard; entries: GiftEntry[] }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
const refresh = (qc: ReturnType<typeof useQueryClient>) => { for (const k of ["gift-cards", "gift-card", "gift-settings"]) qc.invalidateQueries({ queryKey: [k] }); };

export function useGiftSettings(enabled = true) {
  return useQuery({ queryKey: ["gift-settings"], enabled, retry: false, queryFn: () => get<GiftSettings>("/giftcards/settings/") });
}
export function useSaveGiftSettings() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: Partial<GiftSettings>) => patch<GiftSettings>("/giftcards/settings/", b), onSuccess: () => refresh(qc), onError: fail });
}
export function useGiftCards(q: string, state: string, enabled = true) {
  return useQuery({ queryKey: ["gift-cards", q, state], enabled, retry: false, queryFn: () => get<GiftList>(`/giftcards/cards/?q=${encodeURIComponent(q)}&state=${state}`) });
}
export function useGiftCard(id?: string) {
  return useQuery({ queryKey: ["gift-card", id], enabled: !!id, queryFn: () => get<GiftDetail>(`/giftcards/cards/${id}/`) });
}
export function useSellGiftCard() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: { amount_paise: number; method: string; buyer_name?: string; buyer_phone?: string }) => post<{ card: GiftCard }>("/giftcards/cards/", b), onSuccess: () => refresh(qc), onError: fail });
}
/** Looking a code up: used on the billing screen before the card is spent. */
export function useLookupGiftCard() {
  return useMutation({ mutationFn: (code: string) => get<{ card: GiftCard }>(`/giftcards/lookup/?code=${encodeURIComponent(code)}`).then((r) => r.card) });
}
function useCardAction<T>(id: string, path: string) {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: T) => api<GiftDetail>("POST", `/giftcards/cards/${id}/${path}/`, b), onSuccess: () => { refresh(qc); qc.invalidateQueries({ queryKey: ["gift-card", id] }); }, onError: fail });
}
export const useVoidGiftCard = (id: string) => useCardAction<{ reason: string; refund_method: string }>(id, "void");
export const useAdjustGiftCard = (id: string) => useCardAction<{ amount_paise: number; note: string }>(id, "adjust");
export const useExtendGiftCard = (id: string) => useCardAction<{ expires_on: string }>(id, "extend");
