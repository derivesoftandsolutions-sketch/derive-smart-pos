import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";
import type { DiscountMode } from "@/lib/billing";
import type { Invoice, InvoiceFilters, SalesSettings } from "./types";

export const INVOICE_PAGE = 25;
const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export interface NewBill {
  lines: { product_id: string; qty: string }[];
  pay: "cash" | "upi" | "card" | "credit" | "wallet";
  discount?: { mode: DiscountMode; value: string };
  cash_given?: string;
  customer_id?: string;   // the customer picked for the bill (needed for udhaar)
  paid_now?: string;      // udhaar bills: what the customer pays now
  scale?: { product_id: string; grams: number }[];   // lines whose weight came from the scale (kept in the audit log)
}

export function useCreateInvoice() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (bill: NewBill) => post<{ invoice: Invoice }>("/sales/invoices/", bill),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["products"] }); qc.invalidateQueries({ queryKey: ["invoices"] }); qc.invalidateQueries({ queryKey: ["summary"] }); }, // stock went down
    onError: fail,
  });
}

export function useInvoices(f: InvoiceFilters) {
  const params = new URLSearchParams({ q: f.q, limit: String(INVOICE_PAGE), offset: String(f.offset) });
  if (f.status) params.set("status", f.status);
  if (f.from) params.set("from", f.from);
  if (f.to) params.set("to", f.to);
  return useQuery({ queryKey: ["invoices", "list", params.toString()], queryFn: () => get<{ invoices: Invoice[]; total: number }>(`/sales/invoices/?${params}`) });
}

export function useInvoice(id?: string) {
  return useQuery({ queryKey: ["invoices", "item", id], enabled: !!id, queryFn: async () => (await get<{ invoice: Invoice }>(`/sales/invoices/${id}/`)).invoice });
}

export function useCancelInvoice() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => post<{ invoice: Invoice }>(`/sales/cancel/${id}/`, { reason }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["invoices"] }); qc.invalidateQueries({ queryKey: ["products"] }); qc.invalidateQueries({ queryKey: ["summary"] }); },
    onError: fail,
  });
}

export function useSalesSettings() {
  return useQuery({ queryKey: ["sales-settings"], queryFn: async () => (await get<{ settings: SalesSettings }>("/sales/settings/")).settings });
}

export function useSaveSalesSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<SalesSettings>) => patch<{ settings: SalesSettings }>("/sales/settings/", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sales-settings"] }),
    onError: fail,
  });
}
