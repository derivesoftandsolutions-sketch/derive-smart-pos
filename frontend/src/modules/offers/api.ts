import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, del, get, patch, post, upload } from "@/lib/api";

export type OfferKind = "percent" | "amount" | "bxgy";
export type Scope = "all" | "category" | "product";
export type OfferStatus = "running" | "scheduled" | "expired" | "off";
export interface Offer {
  id: string; name: string; kind: OfferKind; percent_bp: number; amount_paise: number; buy_qty: number; free_qty: number;
  scope: Scope; scope_ids: string[]; scope_names: Record<string, string>; starts_on: string | null; ends_on: string | null; is_active: boolean; status: OfferStatus;
}
export interface Coupon {
  id: string; code: string; kind: "percent" | "amount"; percent_bp: number; amount_paise: number; min_bill_paise: number; max_discount_paise: number;
  usage_limit: number; auto: boolean; used: number; starts_on: string | null; ends_on: string | null; is_active: boolean; status: string;
}
export interface Gift {
  id: string; name: string; scope: "product" | "category"; scope_ids: string[]; scope_names: Record<string, string>; buy_qty: number; trigger: "qty" | "spend"; min_bill_paise: number; worth_paise: number; stock: number | null;
  starts_on: string | null; ends_on: string | null; is_active: boolean; status: string; image_url: string | null; thumb_url: string | null;
}
export interface EarnedGift { id: string; name: string; qty: number; thumb_url: string | null; trigger?: "qty" | "spend"; min_bill_paise?: number; worth_paise?: number }
export interface Preview {
  line_discounts: number[]; by_product: Record<string, number>; applied: { id: string; name: string; amount_paise: number }[]; offers_paise: number;
  coupon: { code: string; discount_paise: number; auto?: boolean } | null; coupon_error: string; gifts: EarnedGift[];
}
export interface OfferSettings { cashier_max_percent: string; cashier_max_bp: number; enabled: boolean }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
export const isLocked = (e: unknown) => e instanceof ApiError && e.code === "FEATURE_LOCKED";

export function useOffers() {
  return useQuery({ queryKey: ["offers"], retry: false, queryFn: async () => (await get<{ offers: Offer[] }>("/offers/")).offers });
}
export function useCoupons() {
  return useQuery({ queryKey: ["coupons"], retry: false, queryFn: async () => (await get<{ coupons: Coupon[] }>("/offers/coupons/")).coupons });
}
export function useGifts() {
  return useQuery({ queryKey: ["gifts"], retry: false, queryFn: async () => (await get<{ gifts: Gift[] }>("/offers/gifts/")).gifts });
}
export function useOfferSettings() {
  return useQuery({ queryKey: ["offer-settings"], queryFn: () => get<OfferSettings>("/offers/settings/") });
}

/** What the offers and the coupon take off the bill on screen. The server works out the same numbers again when the bill is saved. */
export function usePreview(lines: { product_id: string; qty: string }[], coupon: string) {
  return useQuery({
    queryKey: ["offer-preview", lines, coupon], enabled: lines.length > 0, placeholderData: keepPreviousData,
    queryFn: () => post<Preview>("/offers/preview/", { lines, coupon }),
  });
}

function useRefresh() {
  const qc = useQueryClient();
  return () => { for (const k of ["offers", "coupons", "gifts", "offer-settings", "offer-preview"]) qc.invalidateQueries({ queryKey: [k] }); };
}

export function useSaveOffer(id?: string) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Record<string, unknown>) => (id ? patch<{ offer: Offer }>(`/offers/${id}/`, b) : post<{ offer: Offer }>("/offers/", b)), onSuccess: refresh, onError: fail });
}
export function useSaveCoupon(id?: string) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Record<string, unknown>) => (id ? patch<{ coupon: Coupon }>(`/offers/coupons/${id}/`, b) : post<{ coupon: Coupon }>("/offers/coupons/", b)), onSuccess: refresh, onError: fail });
}
export function useSaveLimit() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (cashier_max_percent: string) => patch<OfferSettings>("/offers/settings/", { cashier_max_percent }), onSuccess: refresh, onError: fail });
}

/** Save a gift's details, then its picture: `file` = a new picture, `removePicture` = take the old one away. */
export function useSaveGift(id?: string) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: async ({ body, file, removePicture }: { body: Record<string, unknown>; file?: File | null; removePicture?: boolean }) => {
      let { gift } = await (id ? patch<{ gift: Gift }>(`/offers/gifts/${id}/`, body) : post<{ gift: Gift }>("/offers/gifts/", body));
      if (file) gift = (await upload<{ gift: Gift }>(`/offers/gifts/${gift.id}/image/`, file)).gift;
      else if (removePicture && gift.image_url) gift = (await del<{ gift: Gift }>(`/offers/gifts/${gift.id}/image/`)).gift;
      return gift;
    },
    onSuccess: refresh, onError: (e) => { refresh(); fail(e); },
  });
}
export function useDeleteGift() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (id: string) => del(`/offers/gifts/${id}/`), onSuccess: refresh, onError: fail });
}
