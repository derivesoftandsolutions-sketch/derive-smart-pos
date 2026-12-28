import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export type Transport = "auto" | "usb" | "cups" | "network";
export type CutMode = "full" | "partial" | "feed_cut" | "esc_i" | "esc_m";
export interface PrintSettings {
  paper_width: 58 | 80; transport: Transport; usb_path: string; cups_name: string; net_host: string; net_port: number;
  drawer_pins: "both" | "2" | "5" | "dle" | "all"; cut_mode: CutMode; feed_lines: number; copies: number; auto_print: boolean; open_drawer: boolean; cut: boolean; qr: boolean; chars_per_line: number;
}
export interface DetectedPrinter { vendor_id: string; product_id: string; name: string }
export interface PrintDevices { usb: string[]; cups: string[]; detected: DetectedPrinter[]; status: "ready" | "no_permission" | "no_driver" | "none" }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export function usePrintSettings() {
  return useQuery({ queryKey: ["print-settings"], queryFn: async () => (await get<{ settings: PrintSettings }>("/printing/settings/")).settings });
}

export function useSavePrintSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<PrintSettings>) => patch<{ settings: PrintSettings }>("/printing/settings/", body),
    onSuccess: (r) => qc.setQueryData(["print-settings"], r.settings),
    onError: fail,
  });
}

export function usePrintDevices(enabled = true) {
  return useQuery({ queryKey: ["print-devices"], enabled, refetchInterval: 4000,   // plug the printer in and it shows up by itself
     queryFn: () => get<PrintDevices>("/printing/devices/") });
}

export function useTestPrint() {
  return useMutation({ mutationFn: () => post<{ message: string }>("/printing/test/"), onSuccess: (r) => toast.success(r.message), onError: fail });
}

export function useOpenDrawer() {
  return useMutation({ mutationFn: () => post<{ message: string }>("/printing/drawer/"), onSuccess: (r) => toast.success(r.message), onError: fail });
}

/** Sends a saved bill to the thermal printer. `quiet` hides the success toast (used by auto-print). */
export function usePrintReceipt(quiet = false) {
  return useMutation({
    mutationFn: (id: string) => post<{ message: string; duplicate: boolean }>(`/printing/print/${id}/`),
    onSuccess: (r) => { if (!quiet) toast.success(r.duplicate ? "Duplicate copy printed" : r.message); },
    onError: (e) => toast.error(e instanceof ApiError ? `Could not print: ${e.message}` : "Could not print."),
  });
}

/** Feed and cut with the saved method, or with `mode` to try another one before saving it. */
export function useTestCut() {
  return useMutation({ mutationFn: (mode?: CutMode) => post<{ message: string }>("/printing/cut-test/", mode ? { mode } : {}), onSuccess: (r) => toast.success(r.message), onError: fail });
}

export interface SlipItem { left?: string; right?: string; rule?: boolean; text?: string; center?: boolean; bold?: boolean }
/** Print a short text slip (for example a shift summary) on the receipt printer. */
export function usePrintSlip() {
  return useMutation({
    mutationFn: (b: { title: string; items: SlipItem[] }) => post<{ message: string }>("/printing/slip/", b),
    onSuccess: (r) => toast.success(r.message),
    onError: (e) => toast.error(e instanceof ApiError ? `Could not print: ${e.message}` : "Could not print."),
  });
}
