import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, del, get, patch, post } from "@/lib/api";

export type CounterStatus = "not_connected" | "expired" | "offline" | "online" | "billing" | "off";
export interface Counter {
  id: string; number: number; name: string; daily: boolean; is_active: boolean; status: CounterStatus; device: string;
  paired_at: string | null; paired_until: string | null; link_base: string; last_seen_at: string | null; cashier: string; last_cashier: string;
  bills_today: number; sold_today_paise: number; last_bill_at: string | null; link_open: boolean; signed_in: boolean;
}
export interface NameService { running: boolean; name: string; error: string }
export interface CounterSettings { require_link: boolean; base_url: string; use_name: boolean; host_name: string; name_service: NameService; limit: number; used: number }
export interface CountersData { counters: Counter[]; settings: CounterSettings; addresses: string[] }
export interface DeviceInfo { counter: { number: number; name: string; daily: boolean } | null; why: string; require_link: boolean }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
export const isLocked = (e: unknown) => e instanceof ApiError && e.code === "FEATURE_LOCKED";

/** The owner's live list. It asks again every 5 seconds, so "connected" and "billing" change on their own. */
export function useCounters() {
  return useQuery({ queryKey: ["counters"], retry: false, refetchInterval: 5000, queryFn: () => get<CountersData>("/counters/") });
}
function useRefresh() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: ["counters"] });
}
export function useCreateCounter() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: { name: string; daily: boolean; base: string }) => post<{ counter: Counter; token: string }>("/counters/", b), onSuccess: refresh, onError: fail });
}
export function useUpdateCounter() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: ({ id, ...b }: { id: string; name?: string; daily?: boolean; is_active?: boolean }) => patch<{ counter: Counter }>(`/counters/${id}/`, b), onSuccess: refresh, onError: fail });
}
export function useNewLink() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: ({ id, base }: { id: string; base: string }) => post<{ counter: Counter; token: string }>(`/counters/${id}/link/`, { base }), onSuccess: refresh, onError: fail });
}
/** The link that was made and not used yet, so its QR can be shown again. */
export const getOpenLink = (id: string) => get<{ counter: Counter; token: string }>(`/counters/${id}/link/`);
export function useUnpair() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (id: string) => post(`/counters/${id}/unpair/`), onSuccess: refresh, onError: fail });
}
export function useDeleteCounter() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (id: string) => del(`/counters/${id}/`), onSuccess: refresh, onError: fail });
}
export function useSaveCounterSettings() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (b: Partial<Pick<CounterSettings, "require_link" | "base_url" | "use_name" | "host_name">>) => patch("/counters/settings/", b), onSuccess: refresh, onError: fail });
}

const portNow = () => (typeof window !== "undefined" && window.location.port ? `:${window.location.port}` : "");

/** The network-address form of the shop's address: the one the owner typed, else this page's address with this computer's Wi-Fi address in place of "localhost". */
export function ipBase(settings: CounterSettings, addresses: string[]): string {
  if (settings.base_url) return settings.base_url;
  if (typeof window === "undefined") return "";
  const { protocol, hostname } = window.location;
  const local = hostname === "localhost" || hostname === "127.0.0.1" || hostname.endsWith(".local");
  return `${protocol}//${local && addresses[0] ? addresses[0] : hostname}${portNow()}`;
}
/** The name form (http://derivepos.local:3010), or "" when the shop does not use a name. */
export function nameBase(settings: CounterSettings): string {
  return settings.use_name && typeof window !== "undefined" ? `${window.location.protocol}//${settings.host_name}.local${portNow()}` : "";
}
/** What a link and its QR are made with: this computer's address right now (it opens on every phone). The name, when the shop uses one, is the backup. */
export const mainBase = (s: CounterSettings, addresses: string[]) => ipBase(s, addresses);
export interface LinkOptions { link: string; alt: string }
export function linkOptions(token: string, s: CounterSettings, addresses: string[]): LinkOptions {
  const name = nameBase(s);
  return { link: `${ipBase(s, addresses)}/connect/${token}`, alt: name ? `${name}/connect/${token}` : "" };
}
/** A link made with an address this computer no longer has: it cannot open any more. A link made with the name never goes stale. */
export function isStale(c: Counter, s: CounterSettings, addresses: string[]): boolean {
  if (!c.link_base) return false;
  return c.link_base !== ipBase(s, addresses) && c.link_base !== nameBase(s);
}

// ---- the device side
export function useDevice() {
  return useQuery({ queryKey: ["device"], retry: false, refetchInterval: 15000, queryFn: () => get<DeviceInfo>("/counters/device/") });   // asking again every 15 s also tells the owner this counter is alive
}
export const claimLink = (token: string) => post<{ counter: { number: number; name: string; daily: boolean } }>("/counters/claim/", { token });
export const signOffCounter = () => post("/counters/sign-off/").catch(() => undefined);

/** Billing screens call this: every 15 seconds it tells the owner "this counter is alive and this cashier is on it". Returns the counter's name when this device is one. */
export function useCounterHeartbeat(enabled: boolean) {
  const [counter, setCounter] = useState<{ name: string } | null>(null);
  useEffect(() => {
    if (!enabled) return;
    const beat = () => { post<{ counter: { name: string } | null }>("/counters/heartbeat/").then((r) => setCounter(r.counter)).catch(() => undefined); };
    beat();
    const t = setInterval(beat, 15000);
    return () => clearInterval(t);
  }, [enabled]);
  return counter;
}
