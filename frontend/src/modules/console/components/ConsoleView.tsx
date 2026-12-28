"use client";
import { useState } from "react";
import { Copy } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useConsoleMode, useConsoleSettings, useSaveSettings } from "../api";
import { MessagesTab } from "./MessagesTab";
import { OverviewTab } from "./OverviewTab";
import { PlansTab } from "./PlansTab";
import { ShopsTab } from "./ShopsTab";

function SettingsTab() {
  const s = useConsoleSettings().data;
  const save = useSaveSettings();
  const [days, setDays] = useState<string | null>(null);
  if (!s) return <Skeleton className="h-40 w-full max-w-xl" />;
  return (
    <div className="max-w-2xl space-y-4" data-testid="console-settings">
      <Card><CardHeader><CardTitle className="text-base">Licence key for the shops</CardTitle><CardDescription>Every shop's POS needs this public key (setting <code>DSP_LICENCE_PUBKEY</code>) to trust a licence from this server. The private half never leaves this server: back up <code>data/licence-signing.key</code>.</CardDescription></CardHeader>
        <CardContent className="space-y-2"><div className="flex gap-2"><Input readOnly aria-label="Public key" className="font-mono text-xs" value={s.public_key} data-testid="public-key" />
          <Button variant="outline" size="icon" aria-label="Copy public key" onClick={() => navigator.clipboard?.writeText(s.public_key).then(() => toast.success("Copied"))}><Copy className="h-4 w-4" /></Button></div></CardContent></Card>
      <Card><CardHeader><CardTitle className="text-base">Extra days after a plan ends</CardTitle><CardDescription>Shops keep their paid features for this many days after the end date, so a late renewal does not stop the shop.</CardDescription></CardHeader>
        <CardContent><form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); save.mutate({ grace_days: Number(days ?? s.grace_days) }, { onSuccess: () => toast.success("Saved") }); }}>
          <div className="space-y-1.5"><Label htmlFor="gd">Days (0 to 60)</Label><Input id="gd" className="w-28" inputMode="numeric" value={days ?? String(s.grace_days)} onChange={(e) => setDays(e.target.value)} /></div>
          <Button type="submit" disabled={save.isPending}>Save</Button></form></CardContent></Card>
    </div>
  );
}

/** The developer console: all shops, their subscriptions and payments, plans, messages and the numbers. Only on the developer's own server. */
export function ConsoleView() {
  const mode = useConsoleMode();
  if (mode.isPending) return <Skeleton className="h-64 w-full" />;
  if (mode.isError) return <p className="text-sm text-muted-foreground">The developer console runs only on the developer's own server.</p>;
  return (
    <Tabs defaultValue="overview" data-testid="console">
      <TabsList className="mb-4 h-auto flex-wrap"><TabsTrigger value="overview">Overview</TabsTrigger><TabsTrigger value="shops">Shops</TabsTrigger><TabsTrigger value="plans">Plans</TabsTrigger><TabsTrigger value="messages">Messages</TabsTrigger><TabsTrigger value="settings">Settings</TabsTrigger></TabsList>
      <TabsContent value="overview"><OverviewTab /></TabsContent><TabsContent value="shops"><ShopsTab /></TabsContent><TabsContent value="plans"><PlansTab /></TabsContent>
      <TabsContent value="messages"><MessagesTab /></TabsContent><TabsContent value="settings"><SettingsTab /></TabsContent>
    </Tabs>
  );
}
