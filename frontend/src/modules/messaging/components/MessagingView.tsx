"use client";
import { Lock } from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useOverview } from "../api";
import { ChannelCard } from "./ChannelCard";
import { ContactsTab } from "./ContactsTab";
import { DuesTab } from "./DuesTab";
import { HelpTab } from "./HelpTab";
import { OfferTab } from "./OfferTab";

/** WhatsApp and Telegram for the shop's own customers: connect, choose who agreed, send offers, get help. */
export function MessagingView() {
  const q = useOverview();
  const o = q.data;
  if (!o) return <Skeleton className="h-64 w-full max-w-5xl" />;
  return (
    <>
      <PageHeader title="WhatsApp & Telegram" description="Send bills, offers and discounts to your customers from your own accounts." />
      {!o.enabled && (
        <Card className="mb-6 max-w-3xl" data-testid="messaging-locked"><CardContent className="flex items-start gap-3 pt-6"><Lock className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" />
          <p className="text-sm">Messaging is not included in your plan. Open the Help tab to ask us to add it.</p></CardContent></Card>)}
      <Tabs defaultValue={o.enabled ? "connect" : "help"} className="space-y-6">
        <TabsList>
          <TabsTrigger value="connect" disabled={!o.enabled}>Connect</TabsTrigger>
          <TabsTrigger value="customers" disabled={!o.enabled}>Customers</TabsTrigger>
          <TabsTrigger value="offers" disabled={!o.enabled}>Send offer</TabsTrigger>
          <TabsTrigger value="dues" disabled={!o.enabled} data-testid="tab-dues">Money owed</TabsTrigger>
          <TabsTrigger value="help" data-testid="tab-help">Help</TabsTrigger>
        </TabsList>
        <TabsContent value="connect"><div className="grid max-w-5xl gap-6 lg:grid-cols-2"><ChannelCard info={o.whatsapp} /><ChannelCard info={o.telegram} /></div>
          <p className="mt-4 max-w-3xl text-xs text-muted-foreground">You use your own Meta and Telegram accounts. You are responsible for them, for Meta&apos;s message charges (billed to your own Meta account), and for having your customers&apos; agreement before sending offers. Your tokens are kept encrypted on this computer and are never shown again.</p></TabsContent>
        <TabsContent value="customers"><ContactsTab telegramReady={o.telegram.state === "connected"} /></TabsContent>
        <TabsContent value="offers"><OfferTab o={o} /></TabsContent>
        <TabsContent value="dues"><DuesTab o={o} /></TabsContent>
        <TabsContent value="help"><HelpTab contact={o.contact} /></TabsContent>
      </Tabs>
    </>
  );
}
