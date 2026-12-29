"use client";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { toast } from "sonner";
import { get } from "@/lib/api";
import type { Product } from "@/types";
import { Droplet, Gift, Monitor, ReceiptText, ShoppingBag } from "lucide-react";
import { openDisplayWindow } from "@/modules/customer-display/channel";
import { fadeIn } from "@/lib/motion";
import { loadSavedView, usePos } from "@/store/pos.store";
import { useStore } from "@/modules/store/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { BillPanel } from "./BillPanel";
import { CartList } from "./CartList";
import { ProductBrowser } from "./ProductBrowser";
import { useGiftSettings } from "@/modules/giftcards/api";
import { useOilSettings } from "@/modules/oilmill/api";
import { LooseSaleDialog } from "@/modules/oilmill/components/LooseSaleDialog";
import { SellGiftCardDialog } from "@/modules/giftcards/components/SellGiftCardDialog";
import { ScalePanel } from "@/modules/scales/components/ScalePanel";

/** Opens the till with an item already on the bill: /admin/pos?add=<product id>&qty=<milli-units>. The oil mill uses it to bill the expeller charge. */
function AddFromLink() {
  useEffect(() => {
    const q = new URLSearchParams(window.location.search), id = q.get("add"), qty = Number(q.get("qty") ?? "1000");
    if (!id) return;
    window.history.replaceState(null, "", window.location.pathname);
    get<{ product: Product }>(`/catalog/products/${id}/`).then((r) => usePos.getState().add(r.product, Number.isInteger(qty) && qty > 0 ? qty : 1000)).catch(() => toast.error("Could not add that item to the bill."));
  }, []);
  return null;
}

/** The billing screen: products on the left, the bill on the right. Used by both the admin and the cashier layouts. */
export function PosScreen() {
  const count = usePos((s) => s.lines.length);
  const shop = useStore().data?.name;
  const gifts = useGiftSettings();
  const [selling, setSelling] = useState(false);
  const oil = useOilSettings();
  const [loose, setLoose] = useState(false);
  const [billInView, setBillInView] = useState(false);   // on a phone the bill is below the items: the bar below only shows while it is out of sight
  useEffect(() => { loadSavedView(); }, []);
  useEffect(() => {
    const el = document.getElementById("current-bill");
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setBillInView(e.isIntersecting), { threshold: 0.35 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return (
    <motion.div {...fadeIn} className="space-y-4">
      <AddFromLink />
      <div className="flex items-center gap-3">
        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-500 text-white shadow-md shadow-indigo-500/25"><ShoppingBag className="h-5 w-5" /></span>
        <div><h1 className="text-2xl font-semibold leading-tight tracking-tight">Point of Sale</h1><p className="text-sm text-muted-foreground">{shop ? `${shop} · ` : ""}{new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "short" })}</p></div>
        {oil.data?.loose_sale && <Button variant="outline" size="sm" className="ml-auto" onClick={() => setLoose(true)} data-testid="pos-loose"><Droplet className="mr-1.5 h-4 w-4" />Loose oil</Button>}
        {gifts.data?.enabled && <Button variant="outline" size="sm" className={oil.data?.loose_sale ? "" : "ml-auto"} onClick={() => setSelling(true)} data-testid="pos-sell-gift"><Gift className="mr-1.5 h-4 w-4" />Sell gift card</Button>}
        <Button variant="outline" size="sm" className={gifts.data?.enabled || oil.data?.loose_sale ? "" : "ml-auto"} onClick={openDisplayWindow} data-testid="open-display"><Monitor className="mr-1.5 h-4 w-4" />Customer screen</Button>
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-[minmax(0,1fr)_28rem]">
        <div className="min-w-0 space-y-4"><ScalePanel /><ProductBrowser /></div>
        <Card id="current-bill" className="scroll-mt-4 gap-0 overflow-hidden border-indigo-500/20 py-0 shadow-md lg:sticky lg:top-4 lg:self-start">
          <CardHeader className="border-b bg-gradient-to-r from-indigo-500/10 to-violet-500/5 py-3"><CardTitle className="flex items-center justify-between text-base"><span className="flex items-center gap-2"><ReceiptText className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />Current bill</span><span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-xs font-semibold text-white">{count} item{count === 1 ? "" : "s"}</span></CardTitle></CardHeader>
          <CardContent className="space-y-4 pb-4 pt-4">
            <div className="max-h-[calc(100vh-34rem)] min-h-32 overflow-y-auto"><CartList /></div>
            <BillPanel />
          </CardContent>
        </Card>
      </div>
      {count > 0 && !billInView && (
        <div className="fixed inset-x-0 bottom-0 z-30 border-t bg-background/95 p-3 backdrop-blur lg:hidden" data-testid="goto-bill-bar">
          <Button className="h-11 w-full text-base" onClick={() => document.getElementById("current-bill")?.scrollIntoView({ behavior: "smooth", block: "start" })}>Review bill · {count} item{count === 1 ? "" : "s"}</Button>
        </div>
      )}
    <SellGiftCardDialog open={selling} onClose={() => setSelling(false)} shop={shop ?? ""} />
    <LooseSaleDialog open={loose} onClose={() => setLoose(false)} />
    </motion.div>
  );
}
