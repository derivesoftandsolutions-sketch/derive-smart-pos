import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export interface GstSettings { allowed: boolean; enabled: boolean; b2cl_limit_paise: number; filing: "monthly" | "quarterly" }
export interface Tax5 { igst_paise: number; cgst_paise: number; sgst_paise: number; cess_paise: number }
export interface RateRow extends Tax5 { rate_bp: number; taxable_paise: number }
export interface B2bRow extends RateRow { gstin: string; name: string; number: string; date: string; value_paise: number; pos: string }
export interface B2clRow extends RateRow { number: string; date: string; value_paise: number; pos: string }
export interface B2csRow extends RateRow { pos: string }
export interface CdnrRow extends RateRow { gstin: string; name: string; number: string; date: string; invoice_number: string; invoice_date: string; value_paise: number; pos: string }
export interface CdnurRow extends RateRow { number: string; date: string; invoice_number: string; invoice_date: string; value_paise: number; pos: string }
export interface HsnRow extends RateRow { hsn: string; name: string; uqc: string; qty_milli: number; total_paise: number }
export interface ItcRow extends RateRow { gstin: string; name: string; number: string; bill_no: string; date: string; value_paise: number; pos: string }
export interface GstCheck { code: string; message: string; count: number }
export interface GstReport {
  period: { from: string; to: string }; shop: { name: string; gstin: string; state_code: string; state: string }; enabled: boolean;
  b2b: B2bRow[]; b2cl: B2clRow[]; b2cs: B2csRow[]; cdnr: CdnrRow[]; cdnur: CdnurRow[]; hsn: HsnRow[]; by_rate: RateRow[];
  sales: Omit<RateRow, "rate_bp">; returns: Omit<RateRow, "rate_bp">; net: Omit<RateRow, "rate_bp">;
  counts: { invoices: number; notes: number; b2b: number; b2cl: number };
  gstr3b: {
    outward_taxable: { taxable_paise: number } & Tax5; nil_exempt: { taxable_paise: number };
    inter_state_unregistered: { pos: string; taxable_paise: number; igst_paise: number }[]; tax_payable_paise: number;
    itc: { igst_paise: number; cgst_paise: number; sgst_paise: number }; itc_paise: number; net_payable_paise: number;
  };
  itc: { rows: ItcRow[]; total: RateRow; tax_paise: number; blocked_tax_paise: number; blocked: string[] };
  checks: GstCheck[];
}
export type GstTable = "b2b" | "b2cl" | "b2cs" | "cdnr" | "cdnur" | "hsn" | "summary" | "itc";

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export function useGstSettings(enabled = true) {
  return useQuery({ queryKey: ["gst-settings"], enabled, retry: false, queryFn: () => get<GstSettings>("/gst/settings/") });
}
export function useSaveGstSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (b: Partial<GstSettings>) => patch<GstSettings>("/gst/settings/", b),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["gst-settings"] }); qc.invalidateQueries({ queryKey: ["gst-report"] }); }, onError: fail,
  });
}
export function useGstReport(from: string, to: string) {
  return useQuery({ queryKey: ["gst-report", from, to], retry: false, queryFn: () => get<GstReport>(`/gst/report/?from=${from}&to=${to}`) });
}
export const gstCsvUrl = (table: GstTable, from: string, to: string) => `/api/gst/export/?table=${table}&from=${from}&to=${to}`;

// ---- sending the period's bills to the CA ----
export interface CaConfig { on: boolean; name: string; email: string; phone: string; day: number; auto: boolean; copy_me: boolean; email_ready: boolean }
export interface CaStatus {
  on: boolean; state: "off" | "wait" | "soon" | "due" | "overdue" | "sent"; period: { from: string; to: string; key: string; label: string }; due: string; days_left: number;
  remind_days: number; sent_at: string; error: string; email_ready: boolean; ca_name: string; has_email: boolean; wa_url: string;
}
export const caZipUrl = (from?: string, to?: string) => (from && to ? `/api/gst/ca/zip/?from=${from}&to=${to}` : "/api/gst/ca/zip/");

export function useCaConfig(enabled = true) {
  return useQuery({ queryKey: ["gst-ca-config"], enabled, retry: false, queryFn: () => get<CaConfig>("/gst/ca/config/") });
}
export function useSaveCaConfig() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (b: Partial<CaConfig>) => patch<CaConfig>("/gst/ca/config/", b),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["gst-ca-config"] }); qc.invalidateQueries({ queryKey: ["gst-ca"] }); }, onError: fail,
  });
}
/** The reminder. Looking at it can also send the bills by itself on the due day when "send by itself" is on, so it is checked now and then. */
export function useCaStatus(enabled = true) {
  return useQuery({ queryKey: ["gst-ca"], enabled, retry: false, refetchInterval: 10 * 60 * 1000, queryFn: () => get<CaStatus>("/gst/ca/") });
}
export function useSendToCa() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => post<{ ok: boolean; bills: number; notes: number }>("/gst/ca/send/"),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["gst-ca"] }); toast.success(`Sent: ${r.bills} bills and ${r.notes} credit notes`); }, onError: fail,
  });
}
export function useMarkSentToCa() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: () => post<CaStatus>("/gst/ca/mark-sent/"), onSuccess: () => qc.invalidateQueries({ queryKey: ["gst-ca"] }), onError: fail });
}
