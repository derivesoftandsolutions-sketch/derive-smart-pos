"use client";
import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Wifi } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Switch } from "@/components/ui/switch";
import { type CounterSettings, ipBase, nameBase, useSaveCounterSettings } from "../api";

/** How phones reach this computer: its address now (it can change with the network) or a steady name like derivepos.local. */
export function AddressCard({ s, addresses }: { s: CounterSettings; addresses: string[] }) {
  const save = useSaveCounterSettings();
  const [name, setName] = useState(s.host_name);
  const [typed, setTyped] = useState<string | null>(null);
  useEffect(() => setName(s.host_name), [s.host_name]);
  const now = ipBase(s, addresses);
  const svc = s.name_service;
  return (
    <Card data-testid="address-card">
      <CardHeader><CardTitle className="flex items-center gap-2 text-base"><Wifi className="h-4 w-4" />How phones find this computer</CardTitle>
        <CardDescription>A phone must be on the same Wi-Fi (or hotspot) as this computer. Using a phone's hotspot? Open the link on another device joined to that hotspot: the hotspot phone itself often cannot reach its own clients.</CardDescription></CardHeader>
      <CardContent className="space-y-4">
        <div className="text-sm">This computer&apos;s address right now: <code className="rounded bg-muted px-1.5 py-0.5" data-testid="address-now">{now}</code>
          {addresses.length > 1 && <p className="mt-1 text-xs text-muted-foreground">More than one network found ({addresses.join(", ")}). If links do not open, type the address that matches your phone&apos;s Wi-Fi below.</p>}
          <p className="mt-1 text-xs text-muted-foreground">It changes when you join another Wi-Fi or hotspot. Links made with an old address stop working; the counter cards will tell you.</p></div>

        <label className="flex items-start gap-3 text-sm"><Switch checked={s.use_name} onCheckedChange={(v) => save.mutate({ use_name: v })} data-testid="use-name" />
          <span>Use a name instead of the address (recommended)<span className="block text-xs text-muted-foreground">Links then carry the name, so they keep working when the address changes. Works on most phones, tablets and computers. If a phone cannot open the name, the link dialog also gives the address link.</span></span></label>
        {s.use_name && (
          <div className="space-y-2 pl-0 sm:pl-12">
            <Label htmlFor="hname">Name</Label>
            <div className="flex flex-wrap items-center gap-2"><Input id="hname" className="w-44" value={name} maxLength={30} onChange={(e) => setName(e.target.value)} /><span className="text-sm text-muted-foreground">.local</span>
              <LoadingButton type="button" variant="outline" isLoading={save.isPending} disabled={name === s.host_name} onClick={() => save.mutate({ host_name: name }, { onSuccess: () => toast.success("Name saved. Make new links so they carry it.") })}>Save</LoadingButton></div>
            <p className={`flex items-center gap-1.5 text-xs ${svc.running ? "text-emerald-600" : "text-amber-600"}`} data-testid="name-status">
              {svc.running ? <><CheckCircle2 className="h-3.5 w-3.5" />Announcing {svc.name} on this network. Links will look like {nameBase(s)}/connect/…</>
                : <><AlertTriangle className="h-3.5 w-3.5" />{svc.error || "Starting…"} Links use the address until the name is announced.</>}</p>
          </div>)}

        <div className="space-y-2"><Label htmlFor="addr">Address to use when no name is set (optional)</Label>
          <div className="flex flex-wrap gap-2">
            <Input id="addr" className="max-w-sm" value={typed ?? s.base_url} placeholder={now} onChange={(e) => setTyped(e.target.value)} />
            <LoadingButton type="button" variant="outline" isLoading={save.isPending} disabled={typed === null || typed === s.base_url} onClick={() => save.mutate({ base_url: typed ?? "" }, { onSuccess: () => { setTyped(null); toast.success("Address saved"); } })}>Save</LoadingButton></div>
          <p className="text-xs text-muted-foreground">Leave empty to follow this computer&apos;s Wi-Fi address automatically.</p></div>
      </CardContent>
    </Card>
  );
}
