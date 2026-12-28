import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, post } from "@/lib/api";

export type LicenceMode = "none" | "active" | "grace" | "expired" | "suspended" | "unplanned" | "invalid";
export interface LicenceStatus {
  activated: boolean; key_hint: string; configured: boolean; required: boolean; mode: LicenceMode; plan: string; plan_name: string; shop_name: string; features: string[];
  valid_until: string | null; grace_until: string | null; days_left: number | null; last_ok_at: string | null; last_try_at: string | null; last_error: string; unread: number;
}
export interface DevNotice { id: number; title: string; body: string; kind: "info" | "renewal" | "offer" | "maintenance"; created_at: string; read: boolean }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
const refresh = (qc: ReturnType<typeof useQueryClient>) => { for (const k of ["licence", "licence-notices"]) qc.invalidateQueries({ queryKey: [k] }); };

export function useLicence(enabled = true) {
  return useQuery({ queryKey: ["licence"], enabled, retry: false, staleTime: 60_000, queryFn: () => get<LicenceStatus>("/licence/status/") });
}
/** Once when the app is opened: the server syncs only if a sync is due (every few hours) and never fails. */
export function useLicenceTick() {
  const qc = useQueryClient();
  useEffect(() => {
    let dead = false;
    post<LicenceStatus>("/licence/tick/").then((s) => { if (!dead) { qc.setQueryData(["licence"], s); qc.invalidateQueries({ queryKey: ["licence-notices"] }); } }).catch(() => undefined);
    return () => { dead = true; };
  }, [qc]);
}
export function useActivate() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (key: string) => post<LicenceStatus>("/licence/activate/", { key }), onSuccess: () => refresh(qc), onError: fail });
}
export function useSyncNow() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: () => post<LicenceStatus>("/licence/sync/"), onSuccess: () => { refresh(qc); toast.success("Up to date"); }, onError: fail });
}
export function useDevNotices(enabled = true) {
  return useQuery({ queryKey: ["licence-notices"], enabled, retry: false, queryFn: async () => (await get<{ notices: DevNotice[] }>("/licence/notices/")).notices });
}
export function useReadNotice() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (id: number) => post(`/licence/notices/${id}/read/`), onSuccess: () => refresh(qc) });
}
