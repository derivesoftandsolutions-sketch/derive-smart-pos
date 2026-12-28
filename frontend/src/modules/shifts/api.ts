import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";
import type { Shift, ShiftsSettings } from "./types";

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export function useCurrentShift(enabled = true) {
  return useQuery({ queryKey: ["shifts", "current"], enabled, refetchInterval: 30_000, queryFn: async () => (await get<{ shift: Shift | null }>("/shifts/current/")).shift });
}

export function useShifts(status: string, offset: number) {
  return useQuery({ queryKey: ["shifts", "list", status, offset], queryFn: () => get<{ shifts: Shift[]; total: number }>(`/shifts/shifts/?status=${status}&limit=25&offset=${offset}`) });
}

export function useShift(id?: string) {
  return useQuery({ queryKey: ["shifts", "item", id], enabled: !!id, queryFn: async () => (await get<{ shift: Shift }>(`/shifts/shifts/${id}/`)).shift });
}

function useShiftAction<T>(path: string) {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (body: T) => post<{ shift: Shift }>(path, body), onSuccess: () => qc.invalidateQueries({ queryKey: ["shifts"] }), onError: fail });
}

export const useOpenShift = () => useShiftAction<{ opening_paise: number }>("/shifts/open/");
export const useCashMove = () => useShiftAction<{ kind: "in" | "out"; amount_paise: number; reason: string }>("/shifts/move/");
export const useCloseShift = () => useShiftAction<{ counted_paise: number; note: string }>("/shifts/close/");

export function useShiftsSettings() {
  return useQuery({ queryKey: ["shifts-settings"], queryFn: () => get<ShiftsSettings>("/shifts/settings/") });
}

export function useSaveShiftsSettings() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (body: Partial<ShiftsSettings>) => patch<ShiftsSettings>("/shifts/settings/", body), onSuccess: () => qc.invalidateQueries({ queryKey: ["shifts-settings"] }), onError: fail });
}
