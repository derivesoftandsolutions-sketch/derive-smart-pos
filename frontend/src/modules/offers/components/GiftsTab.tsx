"use client";
import { useState } from "react";
import { Gift as GiftIcon, Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { rupees } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { type Gift, useDeleteGift, useGifts, useSaveGift } from "../api";
import { GiftFormDialog } from "./GiftFormDialog";

const TONE: Record<string, "default" | "secondary" | "destructive" | "outline"> = { running: "default", scheduled: "outline", expired: "secondary", off: "secondary", "out of stock": "destructive" };

function rule(g: Gift) {
  if (g.trigger === "spend") return `Bill of ${rupees(g.min_bill_paise)} or more${g.worth_paise ? ` · worth ${rupees(g.worth_paise)}` : ""}`;
  const names = g.scope_ids.map((id) => g.scope_names[id]).filter(Boolean);
  const shown = names.length > 3 ? `${names.slice(0, 3).join(", ")} +${names.length - 3} more` : names.join(", ");
  return `Buy ${g.buy_qty} of ${shown || (g.scope === "category" ? "chosen categories" : "chosen products")}`;
}

function GiftSwitch({ gift }: { gift: Gift }) {
  const save = useSaveGift(gift.id);
  return <Switch checked={gift.is_active} aria-label={`Switch ${gift.name} on or off`} disabled={save.isPending} onCheckedChange={(v) => save.mutate({ body: { is_active: v } })} />;
}

/** The gifts the shop gives: name, picture, what must be bought. Real delete: the picture goes too; old bills keep the gift's name. */
export function GiftsTab() {
  const list = useGifts();
  const del = useDeleteGift();
  const [edit, setEdit] = useState<Gift | undefined>();
  const [open, setOpen] = useState(false);
  const [ask, setAsk] = useState<Gift | null>(null);
  return (
    <>
      <div className="mb-4 flex justify-end"><Button onClick={() => { setEdit(undefined); setOpen(true); }} data-testid="add-gift"><Plus className="mr-1 h-4 w-4" />New gift</Button></div>
      {!list.data ? <Skeleton className="h-40 w-full" /> : list.data.length === 0 ? (
        <Card><CardContent className="p-6 text-sm text-muted-foreground" data-testid="gifts-empty">No gifts yet. Add one, for example a steel glass free with every 1 ltr sesame oil.</CardContent></Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" data-testid="gift-list">
          {list.data.map((g) => (
            <Card key={g.id} data-testid="gift-card"><CardContent className="flex gap-3 p-4">
              <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-lg border bg-muted">
                {g.thumb_url /* eslint-disable-next-line @next/next/no-img-element */ ? <img src={g.thumb_url} alt={g.name} className="h-full w-full object-cover" /> : <GiftIcon className="h-8 w-8 text-muted-foreground" />}
              </div>
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex items-start justify-between gap-2"><p className="truncate font-medium" data-testid="gift-name">{g.name}</p><GiftSwitch gift={g} /></div>
                <p className="line-clamp-2 text-xs text-muted-foreground">{rule(g)}</p>
                <div className="flex flex-wrap items-center gap-2 text-xs"><Badge variant={TONE[g.status] ?? "secondary"}>{g.status}</Badge>{g.stock !== null && <span className="text-muted-foreground">{g.stock} left</span>}</div>
                <div className="flex gap-1 pt-1">
                  <Button size="sm" variant="outline" className="h-8" onClick={() => { setEdit(g); setOpen(true); }} aria-label={`Edit ${g.name}`}><Pencil className="mr-1 h-3.5 w-3.5" />Edit</Button>
                  <Button size="sm" variant="outline" className="h-8 text-destructive" onClick={() => setAsk(g)} aria-label={`Delete ${g.name}`}><Trash2 className="mr-1 h-3.5 w-3.5" />Delete</Button>
                </div>
              </div>
            </CardContent></Card>
          ))}
        </div>)}
      <GiftFormDialog open={open} onClose={() => setOpen(false)} gift={edit} />
      <AlertDialog open={!!ask} onOpenChange={(o) => !o && setAsk(null)}>
        <AlertDialogContent data-testid="gift-delete">
          <AlertDialogHeader><AlertDialogTitle>Delete {ask?.name}?</AlertDialogTitle><AlertDialogDescription>The gift and its picture are removed. Bills already given keep the gift&apos;s name.</AlertDialogDescription></AlertDialogHeader>
          <AlertDialogFooter><AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction onClick={async () => { if (!ask) return; try { await del.mutateAsync(ask.id); } catch { return; } toast.success("Gift deleted"); setAsk(null); }}>Delete gift</AlertDialogAction></AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
