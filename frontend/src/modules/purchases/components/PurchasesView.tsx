"use client";
import { useEffect, useState } from "react";
import { Lock } from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { usePurchaseDraft } from "@/store/purchase-draft.store";
import { useBusiness } from "@/modules/store/api";
import { isLocked, usePurchases } from "../api";
import { PurchaseForm } from "./PurchaseForm";
import { PurchaseList } from "./PurchaseList";
import { SupplierList } from "./SupplierList";

/** Purchases page: the list, a new purchase, and the suppliers (what the shop owes). */
export function PurchasesView() {
  const hasDraft = usePurchaseDraft((s) => !!s.draft);
  const [tab, setTab] = useState(hasDraft ? "new" : "list");
  const probe = usePurchases("", 0);
  const biz = useBusiness();
  if (isLocked(probe.error)) return (
    <>
      <PageHeader title="Purchases" description="Stock you buy from suppliers." />
      <Card className="max-w-xl" data-testid="purchases-locked"><CardContent className="flex items-center gap-3 pt-6"><Lock className="h-5 w-5 text-muted-foreground" /><p className="text-sm">Purchases and suppliers are not included in your plan. Ask to add them.</p></CardContent></Card>
    </>
  );
  return (
    <>
      <PageHeader title="Purchases" description={biz.maker ? "Record what you make (production cost) and the raw material you buy. Saving adds the stock and can update the cost." : "Stock you buy from suppliers. Saving a purchase adds the stock and can update the purchase price."} />
      <Tabs value={tab} onValueChange={setTab}>
        <TabsList className="mb-4"><TabsTrigger value="list">{biz.maker ? "Stock in" : "Purchases"}</TabsTrigger>{biz.maker && <TabsTrigger value="make">New production</TabsTrigger>}<TabsTrigger value="new">{biz.maker ? "New raw material purchase" : "New purchase"}</TabsTrigger><TabsTrigger value="suppliers">Suppliers</TabsTrigger></TabsList>
        <TabsContent value="list"><PurchaseList /></TabsContent>
        {biz.maker && <TabsContent value="make"><PurchaseForm kind="production" onDone={() => setTab("list")} /></TabsContent>}
        <TabsContent value="new"><PurchaseForm onDone={() => setTab("list")} /></TabsContent>
        <TabsContent value="suppliers"><SupplierList /></TabsContent>
      </Tabs>
    </>
  );
}
