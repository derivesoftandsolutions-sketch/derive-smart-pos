import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, get, patch, post } from "@/lib/api";

export interface MeetingSettings { allowed: boolean; enabled: boolean }
export interface Invite { id: number; peer: string; user_id: string; name: string; user_name: string; status: "issued" | "revoked"; joined: boolean; present: boolean; code?: string }
export interface Meeting { id: string; title: string; host_name: string; status: "live" | "ended"; created_at: string; ended_at: string | null; invites: Invite[] }
export interface Person { id: string; name: string; email: string }
export interface Invitation { meeting_id: string; title: string; host_name: string; created_at: string; code: string }
export interface RoomInfo { meeting: { id: string; title: string; host_name: string }; me: { peer: string; name: string; host: boolean }; ice_servers: RTCIceServer[] }
export interface Participant { peer: string; name: string; host: boolean; present: boolean }
export interface ChatLine { id: number; peer: string; name: string; text: string; at: string }
export interface Signal { id: number; from: string; kind: "offer" | "answer" | "ice" | "bye"; data: unknown }
export interface Poll { status: "live" | "ended" | "removed"; me?: string; participants: Participant[]; signals: Signal[]; chat: ChatLine[] }

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");
const KEYS = ["meet-settings", "meet-list", "meet-mine", "meet-people"];

export function useMeetingSettings(enabled = true) {
  return useQuery({ queryKey: ["meet-settings"], enabled, retry: false, queryFn: () => get<MeetingSettings>("/meetings/settings/") });
}
export function useSaveMeetingSettings() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (enabled: boolean) => patch<MeetingSettings>("/meetings/host/settings/", { enabled }), onSuccess: () => KEYS.forEach((k) => qc.invalidateQueries({ queryKey: [k] })), onError: fail });
}
export function usePeople(enabled: boolean) {
  return useQuery({ queryKey: ["meet-people"], enabled, retry: false, queryFn: async () => (await get<{ people: Person[] }>("/meetings/host/people/")).people });
}
export function useMeetings(enabled: boolean) {
  return useQuery({ queryKey: ["meet-list"], enabled, retry: false, refetchInterval: 5000, queryFn: async () => (await get<{ meetings: Meeting[] }>("/meetings/host/meetings/")).meetings });
}
export function useMyInvitations(enabled: boolean) {
  return useQuery({ queryKey: ["meet-mine"], enabled, retry: false, refetchInterval: 5000, queryFn: async () => (await get<{ invitations: Invitation[] }>("/meetings/mine/")).invitations });
}
export function useCreateMeeting() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (b: { title: string; invitees: { user_id: string; label: string }[] }) => post<{ meeting: Meeting }>("/meetings/host/meetings/", b), onSuccess: () => qc.invalidateQueries({ queryKey: ["meet-list"] }), onError: fail });
}
export function useEndMeeting() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (id: string) => post<{ meeting: Meeting }>(`/meetings/host/meetings/${id}/end/`), onSuccess: () => qc.invalidateQueries({ queryKey: ["meet-list"] }), onError: fail });
}
export function useInvitePerson() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (v: { id: string; user_id: string; label: string }) => post<{ invite: Invite }>(`/meetings/host/meetings/${v.id}/invites/`, { user_id: v.user_id, label: v.label }), onSuccess: () => qc.invalidateQueries({ queryKey: ["meet-list"] }), onError: fail });
}
export function useRevokeInvite() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (v: { id: string; invite: number }) => post(`/meetings/host/meetings/${v.id}/invites/${v.invite}/revoke/`), onSuccess: () => qc.invalidateQueries({ queryKey: ["meet-list"] }), onError: fail });
}
export const joinWithCode = (code: string) => post<RoomInfo>("/meetings/join/", { code });
export const enterRoom = (id: string) => post<RoomInfo>(`/meetings/room/${id}/enter/`);
export const pollRoom = (id: string, signal: number, chat: number) => get<Poll>(`/meetings/room/${id}/poll/?signal=${signal}&chat=${chat}`);
export const sendSignal = (id: string, to: string, kind: Signal["kind"], data: unknown) => post(`/meetings/room/${id}/signal/`, { to, kind, data });
export const sendChat = (id: string, text: string) => post(`/meetings/room/${id}/chat/`, { text });
