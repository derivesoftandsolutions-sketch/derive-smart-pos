import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";
import type { CreditNote, NewReturn, ReturnableBill, ReturnsSettings } from "./types";

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export function useLookup(number: string) {
  return useQuery({ queryKey: ["returns", "lookup", number], enabled: number.trim().length > 0, retry: false,
    queryFn: () => get<{ bill: ReturnableBill; returns: CreditNote[] }>(`/returns/lookup/?number=${encodeURIComponent(number.trim())}`) });
}

export function useReturns(q: string, offset: number) {
  return useQuery({ queryKey: ["returns", "list", q, offset], queryFn: () => get<{ returns: CreditNote[]; total: number }>(`/returns/returns/?q=${encodeURIComponent(q)}&limit=25&offset=${offset}`) });
}

export function useCreditNote(id?: string) {
  return useQuery({ queryKey: ["returns", "item", id], enabled: !!id, queryFn: async () => (await get<{ return: CreditNote }>(`/returns/returns/${id}/`)).return });
}

export function useCreateReturn() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: NewReturn) => post<{ return: CreditNote }>("/returns/returns/", body),
    onSuccess: () => { for (const k of ["returns", "products", "summary", "invoices", "customers", "customer", "ledger"]) qc.invalidateQueries({ queryKey: [k] }); },
    onError: fail,
  });
}

export function useReturnsSettings() {
  return useQuery({ queryKey: ["returns-settings"], queryFn: () => get<ReturnsSettings>("/returns/settings/") });
}

export function useSaveReturnsSettings() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (body: ReturnsSettings) => patch<ReturnsSettings>("/returns/settings/", body), onSuccess: () => qc.invalidateQueries({ queryKey: ["returns-settings"] }), onError: fail });
}
