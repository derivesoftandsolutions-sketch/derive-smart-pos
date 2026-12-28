"use client";
import { useEffect, useRef, useState } from "react";
import { Download, DoorOpen, Printer, Scissors, Usb } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/store/auth.store";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LoadingButton } from "@/components/ui/LoadingButton";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { type CutMode, type PrintSettings, type Transport, useOpenDrawer, usePrintDevices, usePrintSettings, useSavePrintSettings, useTestCut, useTestPrint } from "../api";

const NONE = "none";
const CUTS: { value: CutMode; label: string }[] = [
  { value: "full", label: "Full cut (works on most printers)" }, { value: "partial", label: "Partial cut (leaves a small hinge)" },
  { value: "feed_cut", label: "Feed and cut (some printers ignore this)" }, { value: "esc_i", label: "Older style, full cut" }, { value: "esc_m", label: "Older style, partial cut" },
];
const STATUS: Record<string, string> = {
  ready: "Ready. The app can use it.",
  no_permission: "Found, but this computer does not let the app use it yet. Run the one-time set-up below.",
  no_driver: "Found, but the computer has not made it available for printing yet. Run the one-time set-up below, then plug it in again.",
  none: "No USB printer found yet. Plug it in and switch it on; this page notices by itself.",
};
const WAYS: { value: Transport; label: string; hint: string }[] = [
  { value: "auto", label: "Find it by itself", hint: "Uses the USB printer if one is plugged in, else the print queue below." },
  { value: "usb", label: "USB cable", hint: "Writes straight to the printer." },
  { value: "cups", label: "Print queue on this computer", hint: "A printer already added in the computer's printer settings." },
  { value: "network", label: "Network printer", hint: "A printer with an Ethernet or Wi-Fi port." },
];

/** Receipt printer set-up: how it is connected, paper size, copies, cash drawer, test print. */
export function PrinterSettingsForm() {
  const { data } = usePrintSettings();
  const canManage = useAuth((s) => s.can("printing.manage"));
  const devices = usePrintDevices(canManage);
  const save = useSavePrintSettings();
  const test = useTestPrint();
  const drawer = useOpenDrawer();
  const cutTest = useTestCut();
  const seen = useRef(-1);
  const [v, setV] = useState<PrintSettings | null>(null);
  useEffect(() => { if (data) setV(data); }, [data]);
  const found = devices.data?.detected ?? [];
  useEffect(() => {                      // tell the person the moment a printer is plugged in (not for one that was already there)
    if (!devices.data) return;
    if (seen.current !== -1 && found.length > seen.current) toast.success(`Printer found: ${found[0].name}`);
    seen.current = found.length;
  }, [devices.data]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!v) return <Skeleton className="h-96 w-full max-w-3xl" />;
  const set = <K extends keyof PrintSettings>(k: K, value: PrintSettings[K]) => setV((cur) => (cur ? { ...cur, [k]: value } : cur));
  const usb = devices.data?.usb ?? [];
  const queues = devices.data?.cups ?? [];
  const noPrinter = v.transport !== "network" && !!devices.data && usb.length === 0 && queues.length === 0;

  async function submit(e?: React.FormEvent) {
    e?.preventDefault();
    if (!v) return false;
    const { chars_per_line: _skip, ...body } = v;
    try { await save.mutateAsync(body); } catch { return false; }
    return true;
  }
  async function saveAndTest() { if (await submit()) test.mutate(); }

  return (
    <form onSubmit={async (e) => { if (await submit(e)) toast.success("Printer settings saved"); }} className="max-w-3xl space-y-6">
      <fieldset disabled={!canManage} className="space-y-6">
        <Card>
          <CardHeader><CardTitle className="text-base">Connection</CardTitle><CardDescription>How this computer reaches the receipt printer.</CardDescription></CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2 sm:col-span-2"><Label htmlFor="way">Printer connected by</Label>
              <Select value={v.transport} onValueChange={(x) => set("transport", x as Transport)}>
                <SelectTrigger id="way" className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent>{WAYS.map((w) => <SelectItem key={w.value} value={w.value}>{w.label}</SelectItem>)}</SelectContent>
              </Select>
              <p className="text-xs text-muted-foreground">{WAYS.find((w) => w.value === v.transport)?.hint}</p></div>
            {(v.transport === "usb" || v.transport === "auto") && (
              <div className="space-y-2"><Label htmlFor="usb">USB printer</Label>
                <Select value={v.usb_path || NONE} onValueChange={(x) => set("usb_path", x === NONE ? "" : x)}>
                  <SelectTrigger id="usb" className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent><SelectItem value={NONE}>First one found</SelectItem>{usb.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}</SelectContent>
                </Select></div>
            )}
            {(v.transport === "cups" || v.transport === "auto") && (
              <div className="space-y-2"><Label htmlFor="queue">Print queue</Label>
                <Select value={v.cups_name || NONE} onValueChange={(x) => set("cups_name", x === NONE ? "" : x)}>
                  <SelectTrigger id="queue" className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent><SelectItem value={NONE}>Not chosen</SelectItem>{queues.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}</SelectContent>
                </Select></div>
            )}
            {v.transport === "network" && (<>
              <div className="space-y-2"><Label htmlFor="host">Printer address</Label><Input id="host" value={v.net_host} onChange={(e) => set("net_host", e.target.value)} placeholder="192.168.1.50" /></div>
              <div className="space-y-2"><Label htmlFor="port">Port</Label><Input id="port" inputMode="numeric" value={v.net_port} onChange={(e) => set("net_port", Number(e.target.value.replace(/\D/g, "")) || 0)} /></div>
            </>)}
            {devices.data && v.transport !== "network" && v.transport !== "cups" && (
              <div className="rounded-lg border p-3 sm:col-span-2" data-testid="detected">
                <p className="flex items-center gap-2 text-sm font-medium"><Usb className="h-4 w-4" />{found.length ? found.map((p) => p.name).join(", ") : "No USB printer detected"}</p>
                <p className="mt-1 text-xs text-muted-foreground" data-testid="detected-status">{STATUS[devices.data.status]}</p>
                {(devices.data.status === "no_permission" || devices.data.status === "no_driver") && (
                  <Button type="button" variant="outline" size="sm" className="mt-2" asChild><a href="/api/printing/setup-script/" download data-testid="setup-script"><Download className="mr-2 h-4 w-4" />Download set-up file</a></Button>)}
                {(devices.data.status === "no_permission" || devices.data.status === "no_driver") && <p className="mt-2 text-xs text-muted-foreground">Open a terminal where the file was saved and run <code className="rounded bg-muted px-1">sudo sh printer-setup.sh</code>. It needs the computer&apos;s password once.</p>}
              </div>)}
            {noPrinter && <Alert className="sm:col-span-2" data-testid="no-printer"><AlertDescription><p>No printer found yet. Plug in the USB printer and switch it on, then reopen this page. On Linux, if printing says “not allowed”, run <code className="rounded bg-muted px-1">sudo chmod 666 /dev/usb/lp0</code> once (or add your user to the <code className="rounded bg-muted px-1">lp</code> group).</p></AlertDescription></Alert>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="text-base">Receipt</CardTitle></CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2"><Label htmlFor="paper">Paper width</Label>
              <Select value={String(v.paper_width)} onValueChange={(x) => set("paper_width", Number(x) as 58 | 80)}>
                <SelectTrigger id="paper" className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="80">80 mm (48 letters a line)</SelectItem><SelectItem value="58">58 mm (32 letters a line)</SelectItem></SelectContent>
              </Select></div>
            <div className="space-y-2"><Label htmlFor="copies">Copies</Label>
              <Select value={String(v.copies)} onValueChange={(x) => set("copies", Number(x))}>
                <SelectTrigger id="copies" className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent>{[1, 2, 3, 4, 5].map((n) => <SelectItem key={n} value={String(n)}>{n}</SelectItem>)}</SelectContent>
              </Select></div>
            <label className="flex items-center gap-2 text-sm sm:col-span-2"><Switch checked={v.auto_print} onCheckedChange={(c) => set("auto_print", c)} data-testid="auto-print" />Print the receipt as soon as a bill is saved</label>
            <label className="flex items-center gap-2 text-sm sm:col-span-2"><Switch checked={v.cut} onCheckedChange={(c) => set("cut", c)} />Cut the paper after each receipt</label>
            {v.cut && (<>
              <div className="space-y-2"><Label htmlFor="cutmode">How the printer cuts</Label>
                <Select value={v.cut_mode} onValueChange={(x) => set("cut_mode", x as CutMode)}>
                  <SelectTrigger id="cutmode" className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent>{CUTS.map((c) => <SelectItem key={c.value} value={c.value}>{c.label}</SelectItem>)}</SelectContent>
                </Select></div>
              <div className="space-y-2"><Label htmlFor="feed">Blank lines before the cut</Label>
                <Input id="feed" inputMode="numeric" value={v.feed_lines} onChange={(e) => set("feed_lines", Math.min(15, Number(e.target.value.replace(/\D/g, "")) || 0))} /></div>
              <p className="text-xs text-muted-foreground sm:col-span-2">Printer does not cut? Choose another method and press “Test cut”. When one cuts, save. If the cut slices through the last line, add blank lines.</p>
              <div className="sm:col-span-2"><LoadingButton type="button" variant="outline" isLoading={cutTest.isPending} loadingText="Cutting…" data-testid="test-cut"
                onClick={async () => { if (await submit()) cutTest.mutate(v.cut_mode); }}><Scissors className="mr-2 h-4 w-4" />Save and test cut</LoadingButton></div>
            </>)}
            <label className="flex items-center gap-2 text-sm sm:col-span-2"><Switch checked={v.qr} onCheckedChange={(c) => set("qr", c)} />Print a QR code with the bill number</label>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="text-base">Cash drawer</CardTitle><CardDescription>The drawer plugs into the printer and opens when a cash bill is printed.</CardDescription></CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <label className="flex items-center gap-2 text-sm sm:col-span-2"><Switch checked={v.open_drawer} onCheckedChange={(c) => set("open_drawer", c)} />Open the drawer for cash bills</label>
            <div className="space-y-2"><Label htmlFor="pins">Drawer connector</Label>
              <Select value={v.drawer_pins} onValueChange={(x) => set("drawer_pins", x as PrintSettings["drawer_pins"])}>
                <SelectTrigger id="pins" className="w-full"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="all">Try everything (safest)</SelectItem><SelectItem value="both">Pin 2 and pin 5</SelectItem><SelectItem value="2">Pin 2 only</SelectItem><SelectItem value="5">Pin 5 only</SelectItem><SelectItem value="dle">Older printers (DLE)</SelectItem></SelectContent>
              </Select></div>
          </CardContent>
        </Card>
      </fieldset>
      <div className="flex flex-wrap gap-2">
        {canManage && <LoadingButton type="submit" isLoading={save.isPending}>Save settings</LoadingButton>}
        {canManage && <LoadingButton type="button" variant="outline" isLoading={test.isPending} loadingText="Printing…" onClick={saveAndTest} data-testid="test-print"><Printer className="mr-2 h-4 w-4" />Save and print a test page</LoadingButton>}
        <LoadingButton type="button" variant="outline" isLoading={drawer.isPending} loadingText="Opening…" onClick={() => drawer.mutate()} data-testid="open-drawer"><DoorOpen className="mr-2 h-4 w-4" />Open cash drawer</LoadingButton>
      </div>
    </form>
  );
}
