import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, post } from "@/lib/api";

export interface BoardRow { product: { id: string; name: string; unit: string; stock_milli: number }; price_paise: number; previous_paise: number | null; at: string; by: string }
export interface Quote { product_id: string; price_paise: number; qty_milli: number; total_paise: number }
export interface Report {
  from: string; to: string;
  pressing: { batches: number; seed_milli: number; oil_milli: number; cake_milli: number; seed_cost_paise: number; yield_bp: number; items: { number: string; oil: string; seed_milli: number; oil_milli: number; cake_milli: number; yield_bp: number; oil_unit_paise: number; at: string }[] };
  job_work: { jobs: number; seed_milli: number; charge_paise: number; collected_jobs: number; collected_paise: number };
  packs: { label: string; oil: string; price_paise: number; cost_paise: number; margin_paise: number; margin_bp: number; packs_filled: number }[];
}
const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export const useBoard = (enabled = true) => useQuery({ queryKey: ["oil-board"], enabled, retry: false, queryFn: () => get<{ items: BoardRow[] }>("/oilmill/board/") });
export const useBoardHistory = (id: string | null) => useQuery({ queryKey: ["oil-board", "history", id], enabled: !!id, queryFn: () => get<{ items: { price_paise: number; at: string; by: string }[] }>(`/oilmill/board/${id}/history/`) });
export function useSetBoard() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: { product_id: string; price_paise: number }) => post("/oilmill/board/", b), onSuccess: () => { qc.invalidateQueries({ queryKey: ["oil-board"] }); qc.invalidateQueries({ queryKey: ["products"] }); }, onError: fail });
}
export const askQuote = (b: { product_id: string; qty_milli?: number; amount_paise?: number }) => post<Quote>("/oilmill/loose/quote/", b);
export const useOilReport = (from: string, to: string) => useQuery({ queryKey: ["oil-report", from, to], retry: false, queryFn: () => get<Report>(`/oilmill/report/?from=${from}&to=${to}`) });
