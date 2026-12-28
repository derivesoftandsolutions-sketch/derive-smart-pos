import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";
import type { Mode, Profile, Unit } from "./logic";

export interface ScaleSettings {
  allowed: boolean; enabled: boolean; mode: Mode; connection: "serial" | "helper" | "simulator"; profile: Profile; baud: number; data_bits: number; parity: "none" | "even" | "odd";
  stop_bits: number; flow: "none" | "hardware"; unit: Unit; poll_command: string; poll_ms: number; stable_ms: number; noise_g: number; min_g: number; pattern: string; pins: string[]; helper_ready: boolean;
}

export function useScaleSettings(enabled = true) {
  return useQuery({ queryKey: ["scale-settings"], enabled, retry: false, queryFn: () => get<ScaleSettings>("/scales/settings/") });
}
export function useSaveScaleSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (b: Partial<ScaleSettings>) => patch<ScaleSettings>("/scales/settings/", b),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["scale-settings"] }),
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Something went wrong."),
  });
}

/** A new token for the helper program. Shown once; the old token stops working. */
export function useMakeHelperToken() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => post<{ token: string }>("/scales/helper-token/", {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["scale-settings"] }),
    onError: (e) => toast.error(e instanceof ApiError ? e.message : "Something went wrong."),
  });
}

export interface LiveLines { seq: number; lines: { seq: number; text: string }[]; age_ms: number | null; port: string }
