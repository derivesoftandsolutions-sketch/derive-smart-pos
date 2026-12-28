"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { CatalogSettings } from "@/modules/catalog/components/CatalogSettings";
import { PosOptionsForm } from "@/modules/store/components/PosOptionsForm";
import { ShiftsSettings } from "@/modules/shifts/components/ShiftsSettings";
import { ReturnsSettings } from "@/modules/returns/components/ReturnsSettings";
import { SalesSettings } from "@/modules/sales/components/SalesSettings";
import { ScaleSettingsCard } from "@/modules/scales/components/ScaleSettingsCard";
import { ShopDetailsForm } from "@/modules/store/components/ShopDetailsForm";

export default function Page() {
  return (
    <>
      <PageHeader title="Store Settings" description="Your shop's details for the bill, and the rules for your products." />
      <Tabs defaultValue="shop">
        <TabsList className="mb-4"><TabsTrigger value="shop">Shop details</TabsTrigger><TabsTrigger value="products">Product rules</TabsTrigger><TabsTrigger value="pos">POS options</TabsTrigger><TabsTrigger value="scale">Scale</TabsTrigger></TabsList>
        <TabsContent value="shop"><ShopDetailsForm /></TabsContent>
        <TabsContent value="products"><CatalogSettings /></TabsContent>
        <TabsContent value="pos" className="space-y-6"><PosOptionsForm /><SalesSettings /><ReturnsSettings /><ShiftsSettings /></TabsContent>
        <TabsContent value="scale"><ScaleSettingsCard /></TabsContent>
      </Tabs>
    </>
  );
}
