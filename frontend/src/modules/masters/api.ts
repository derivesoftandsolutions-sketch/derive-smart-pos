import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";
import { MASTERS } from "./config";
import type { MasterKind, MasterRow } from "./types";

const SINGULAR: Record<MasterKind, string> = { brands: "brand", units: "unit", taxes: "tax", currencies: "currency" };

export const masterKey = (kind: MasterKind) => ["masters", kind] as const;

/** `active`: "1" (default) shows only active rows, "all" also the hidden ones. */
export function useMasterList(kind: MasterKind, active: "1" | "all" = "1") {
  return useQuery({
    queryKey: [...masterKey(kind), active],
    queryFn: async () => (await get<Record<string, MasterRow[]>>(`/masters/${kind}/?active=${active}`))[kind],
  });
}

export function useMasterItem(kind: MasterKind, id: string | undefined) {
  return useQuery({
    queryKey: [...masterKey(kind), "item", id],
    enabled: !!id,
    queryFn: async () => (await get<Record<string, MasterRow>>(`/masters/${kind}/${id}/`))[SINGULAR[kind]],
  });
}

export function useSaveMaster(kind: MasterKind, id?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => (id ? patch(`/masters/${kind}/${id}/`, body) : post(`/masters/${kind}/`, body)),
    onSuccess: () => qc.invalidateQueries({ queryKey: masterKey(kind) }),
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Could not save."),
  });
}

export const masterTitle = (kind: MasterKind) => MASTERS[kind].title;
