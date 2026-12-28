"use client";
import { cn } from "@/lib/utils";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import type { Conversation } from "../api";

const time = (iso: string | null) => (iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "");

export function ConversationList({ items, activeId, onPick }: { items: Conversation[]; activeId: string | null; onPick: (id: string) => void }) {
  if (!items.length) return <p className="p-6 text-center text-sm text-muted-foreground" data-testid="no-people">No one to message yet. Add a cashier first.</p>;
  return (
    <ul className="divide-y" data-testid="conversation-list">
      {items.map((c) => (
        <li key={c.id}>
          <button type="button" onClick={() => onPick(c.id)} data-testid={`chat-${c.name}`}
            className={cn("flex w-full items-center gap-3 px-3 py-3 text-left transition-colors hover:bg-muted/60", activeId === c.id && "bg-muted")}>
            <Avatar className="h-10 w-10"><AvatarFallback>{c.name.slice(0, 1).toUpperCase()}</AvatarFallback></Avatar>
            <span className="min-w-0 flex-1">
              <span className="flex items-baseline justify-between gap-2"><span className="truncate text-sm font-medium">{c.name}</span><span className="shrink-0 text-xs text-muted-foreground">{time(c.last_at)}</span></span>
              <span className="flex items-center justify-between gap-2">
                <span className="truncate text-xs text-muted-foreground">{c.last ? `${c.last_mine ? "You: " : ""}${c.last}` : <span className="capitalize">{c.role}</span>}</span>
                {c.unread > 0 && <Badge className="h-5 min-w-5 justify-center rounded-full px-1.5" data-testid="unread-count">{c.unread}</Badge>}
              </span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
