import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, api, del, get, post } from "@/lib/api";

export type Channel = "whatsapp" | "telegram";
export type ChannelState = "off" | "connected" | "attention" | "paused";

export interface ChannelInfo {
  channel: Channel; state: ChannelState; configured: boolean; problem: string; advice: string; checked_at: string | null;
  token_hint?: string; owner_code?: string;
  config?: { phone_id?: string; waba_id?: string; owner_to?: string; tpl_invoice?: string; tpl_offer?: string; tpl_reminder?: string; tpl_lang?: string;
    display_number?: string; verified_name?: string; bot_username?: string; owner_chat?: string; warnings?: string[] };
}
export interface Contact { email: string; phone: string; whatsapp_link: string }
export interface Overview { enabled: boolean; whatsapp: ChannelInfo; telegram: ChannelInfo; default_country: string; contact: Contact }
export interface Person { phone: string; name: string; whatsapp: boolean; telegram: boolean }
export interface LogRow { at: string; channel: Channel; kind: string; to: string; ok: boolean; error: string; advice: string }
export interface Ticket { id: string; kind: "help" | "setup"; channel: string; contact_name: string; contact_phone: string; contact_email: string; notes: string; status: string; emailed: boolean; created_at: string }

/** A form error with the boxes that need fixing, e.g. {token: "Paste the access token"}. */
export class FieldError extends Error { constructor(message: string, public fields: Record<string, string>) { super(message); } }

async function call<T>(method: "PUT" | "POST", path: string, body: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, { method, credentials: "same-origin", headers: { "Content-Type": "application/json", "X-DSP-Client": "web" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({} as Record<string, unknown>));
  if (!res.ok) throw new FieldError((data.message as string) || "Something went wrong.", (data.fields as Record<string, string>) ?? {});
  return data as T;
}

const KEY = ["messaging"];
const fail = (fallback: string) => (e: unknown) => toast.error(e instanceof ApiError || e instanceof FieldError ? e.message : fallback);

/** Everything on the Messaging page. Locked plans answer 403 FEATURE_LOCKED on the other calls but this one still answers. */
export const useOverview = () => useQuery({ queryKey: KEY, queryFn: () => get<Overview>("/messaging/") });

/** What the billing screen needs: which channels can send now. Cheap, and open to cashiers. */
export const useSendable = () => useQuery({ queryKey: [...KEY, "summary"], queryFn: () => get<{ enabled: boolean; whatsapp: boolean; telegram: boolean }>("/messaging/summary/"), staleTime: 30000 });

export function useSaveChannel(channel: Channel) {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (v: Record<string, string>) => call<ChannelInfo>("PUT", `/messaging/channels/${channel}/`, v), onSuccess: () => qc.invalidateQueries({ queryKey: KEY }) });
}
export function useChannelAction(channel: Channel) {
  const qc = useQueryClient();
  const done = () => qc.invalidateQueries({ queryKey: KEY });
  return {
    check: useMutation({ mutationFn: () => post<ChannelInfo>(`/messaging/channels/${channel}/check/`), onSuccess: done, onError: fail("Could not check.") }),
    pause: useMutation({ mutationFn: (paused: boolean) => post<ChannelInfo>(`/messaging/channels/${channel}/pause/`, { paused }), onSuccess: done, onError: fail("Could not change it.") }),
    disconnect: useMutation({ mutationFn: () => del<ChannelInfo>(`/messaging/channels/${channel}/`), onSuccess: done, onError: fail("Could not disconnect.") }),
  };
}
/** Asks Telegram for new people who sent a code to the bot. Used while a link code is on screen. */
export const pollTelegram = () => post<{ linked: number }>("/messaging/telegram/poll/");

export const useContacts = (q: string) => useQuery({ queryKey: [...KEY, "contacts", q], queryFn: () => get<{ contacts: Person[] }>(`/messaging/contacts/?q=${encodeURIComponent(q)}`) });
export function useSetOptin() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (v: { phone: string; name?: string; whatsapp?: boolean; telegram?: boolean }) => post<Person>("/messaging/contacts/", v), onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "contacts"] }), onError: fail("Could not save.") });
}
export const makeLinkCode = (phone: string, name: string) => post<{ code: string; bot: string }>("/messaging/telegram/link-code/", { phone, name });

export const useSendOffer = () => useMutation({
  mutationFn: (v: { text: string; channels: Channel[] }) => post<{ sent: number; failed: number; skipped: number }>("/messaging/send-offer/", v), onError: fail("Could not send."),
});
export const useSendInvoice = () => useMutation({
  mutationFn: (v: { invoice_id: string; channel: Channel; to?: string }) => post<{ ok: boolean }>("/messaging/send-invoice/", v), onError: fail("Could not send the bill."),
});

export const useLog = () => useQuery({ queryKey: [...KEY, "log"], queryFn: () => get<{ log: LogRow[] }>("/messaging/log/") });
export const useTickets = () => useQuery({ queryKey: [...KEY, "tickets"], queryFn: () => get<{ tickets: Ticket[]; contact: Contact }>("/messaging/tickets/") });
export function useSendTicket() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { kind: "help" | "setup"; channel?: string; contact_name: string; contact_phone: string; contact_email: string; notes: string; include_diagnostics: boolean }) =>
      call<{ ticket: Ticket; contact: Contact }>("POST", "/messaging/tickets/", v),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "tickets"] }),
  });
}

export const isLocked = (e: unknown) => e instanceof ApiError && e.code === "FEATURE_LOCKED";

export interface Due { phone: string; name: string; due_paise: number; telegram: boolean; reminded_at: string | null }
export interface ReminderResult { sent: number; failed: number; skipped_recent: number; skipped_unreachable: number }
/** Customers who owe money and can be reached by phone, biggest debt first. */
export const useDues = (enabled: boolean) => useQuery({ queryKey: [...KEY, "dues"], queryFn: () => get<{ dues: Due[] }>("/messaging/dues/"), enabled });
export function useSendReminders() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { channels: Channel[]; phones?: string[] }) => post<ReminderResult>("/messaging/send-reminders/", v),
    onSuccess: () => qc.invalidateQueries({ queryKey: [...KEY, "dues"] }), onError: fail("Could not send the reminders."),
  });
}
