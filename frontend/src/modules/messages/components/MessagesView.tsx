"use client";
import { useState } from "react";
import { PageHeader } from "@/components/shared/PageHeader";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { useConversations } from "../api";
import { ChatWindow } from "./ChatWindow";
import { ConversationList } from "./ConversationList";

/** The chat page for the owner, managers and cashiers. On a phone it shows the list or the chat, one at a time. */
export function MessagesView() {
  const list = useConversations();
  const [active, setActive] = useState<string | null>(null);
  return (
    <>
      <PageHeader title="Messages" description="Talk to your team, share pictures and your login id." />
      <Card className="h-[calc(100vh-11rem)] min-h-96 flex-row overflow-hidden">
        <div className={cn("w-full shrink-0 overflow-y-auto border-r md:block md:w-72", active && "hidden")}>
          <ConversationList items={list.data?.conversations ?? []} activeId={active} onPick={setActive} />
        </div>
        <div className={cn("min-w-0 flex-1", !active && "hidden md:block")}>
          {active ? <ChatWindow key={active} personId={active} onBack={() => setActive(null)} />
            : <div className="flex h-full items-center justify-center p-6 text-sm text-muted-foreground">Choose a person to start talking.</div>}
        </div>
      </Card>
    </>
  );
}
