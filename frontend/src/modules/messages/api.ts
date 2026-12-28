import { useQuery } from "@tanstack/react-query";
import { ApiError, get } from "@/lib/api";

export interface Conversation { id: string; name: string; role: string; unread: number; last: string; last_at: string | null; last_mine: boolean }
export interface ChatMessage { id: string; mine: boolean; body: string; has_image: boolean; created_at: string; read: boolean }
export interface Thread { person: { id: string; name: string; role: string }; messages: ChatMessage[] }

export const imageUrl = (id: string, thumb = false) => `/api/messages/${id}/image/${thumb ? "?size=thumb" : ""}`;

/** Everyone this person may write to, with unread counts. Refreshes every 5 seconds. */
export const useConversations = () => useQuery({ queryKey: ["chat", "list"], queryFn: () => get<{ conversations: Conversation[]; unread: number }>("/messages/"), refetchInterval: 5000 });

/** One chat. Refreshes every 3 seconds while it is open (opening it also marks their messages as read). */
export const useThread = (id: string | null) => useQuery({ queryKey: ["chat", "thread", id], enabled: !!id, queryFn: () => get<Thread>(`/messages/with/${id}/`), refetchInterval: 3000 });

/** The number on the Messages menu item. */
export const useUnread = (enabled = true) => useQuery({ queryKey: ["chat", "unread"], enabled, queryFn: () => get<{ unread: number }>("/messages/unread/"), refetchInterval: 10000 }).data?.unread ?? 0;

/** Send text and/or one picture (multipart: the picture cannot travel as JSON). */
export async function sendMessage(to: string, body: string, file?: File | null): Promise<ChatMessage> {
  const form = new FormData();
  form.append("body", body);
  if (file) form.append("file", file);
  const res = await fetch(`/api/messages/with/${to}/`, { method: "POST", credentials: "same-origin", headers: { "X-DSP-Client": "web" }, body: form });
  let data: Record<string, unknown> = {};
  try { data = await res.json(); } catch { /* an empty answer */ }
  if (!res.ok) throw new ApiError(res.status, (data.code as string) || "ERROR", (data.message as string) || "Could not send.");
  return data.message as ChatMessage;
}
