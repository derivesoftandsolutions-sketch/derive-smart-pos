import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export interface Material { id: string; name: string; kind: "bottle" | "can" | "other"; size_label: string; maker: string; stock: number; alert_at: number; unit_cost_paise: number; low: boolean; is_active: boolean }
export interface MaterialMove { id: string; delta: number; reason: string; note: string; after: number; by: string; at: string }
export interface Variant {
  id: string; label: string; oil: { id: string; name: string; unit: string }; pack: { id: string; name: string; price_paise: number; stock_milli: number };
  material: { id: string; name: string } | null; size_milli: number; packing_paise: number; labour_paise: number; electricity_paise: number; other_paise: number;
  margin_bp: number; cost_paise: number; suggested_paise: number; is_active: boolean;
}
export interface Fill { id: string; number: string; state: "active" | "cancelled"; variant: { id: string; label: string }; batch: string | null; packs: number; bulk_milli: number; oil_unit_paise: number; pack_cost_paise: number; by: string; at: string }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
function useInvalidate() {
  const qc = useQueryClient();
  return () => { for (const k of ["oil-materials", "oil-alerts", "oil-variants", "oil-fills", "oil-batches", "products"]) qc.invalidateQueries({ queryKey: [k] }); };
}

export const useMaterials = (q: string, hidden: boolean) => useQuery({ queryKey: ["oil-materials", q, hidden], retry: false, queryFn: () => get<{ items: Material[] }>(`/oilmill/materials/?q=${encodeURIComponent(q)}&hidden=${hidden ? 1 : 0}`) });
export const useMaterialAlerts = (enabled = true) => useQuery({ queryKey: ["oil-alerts"], enabled, retry: false, queryFn: () => get<{ items: Material[] }>("/oilmill/materials/alerts/") });
export const useMaterialMoves = (id: string | null) => useQuery({ queryKey: ["oil-materials", "moves", id], enabled: !!id, queryFn: () => get<{ items: MaterialMove[] }>(`/oilmill/materials/${id}/moves/`) });
export function useMaterialAction() {
  const done = useInvalidate();
  return useMutation({
    mutationFn: (a: { kind: "create" | "update" | "receive" | "adjust"; id?: string; body: Record<string, unknown> }) =>
      a.kind === "create" ? post<{ material: Material }>("/oilmill/materials/", a.body)
        : a.kind === "update" ? patch<{ material: Material }>(`/oilmill/materials/${a.id}/`, a.body)
          : post<{ material: Material }>(`/oilmill/materials/${a.id}/${a.kind}/`, a.body),
    onSuccess: done, onError: fail,
  });
}
export const useVariants = (hidden: boolean) => useQuery({ queryKey: ["oil-variants", hidden], retry: false, queryFn: () => get<{ items: Variant[] }>(`/oilmill/variants/?hidden=${hidden ? 1 : 0}`) });
export function useVariantAction() {
  const done = useInvalidate();
  return useMutation({
    mutationFn: (a: { id?: string; body: Record<string, unknown> }) => a.id ? patch<{ variant: Variant }>(`/oilmill/variants/${a.id}/`, a.body) : post<{ variant: Variant }>("/oilmill/variants/", a.body),
    onSuccess: done, onError: fail,
  });
}
export const useFills = () => useQuery({ queryKey: ["oil-fills"], retry: false, queryFn: () => get<{ total: number; items: Fill[] }>("/oilmill/fills/") });
export function useFillAction() {
  const done = useInvalidate();
  return useMutation({
    mutationFn: (a: { cancel?: string; body?: Record<string, unknown> }) => a.cancel ? post<{ fill: Fill }>(`/oilmill/fills/${a.cancel}/cancel/`, {}) : post<{ fill: Fill }>("/oilmill/fills/", a.body ?? {}),
    onSuccess: done, onError: fail,
  });
}
