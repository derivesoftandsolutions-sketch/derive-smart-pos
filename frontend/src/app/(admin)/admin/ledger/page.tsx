"use client";
import { PageHeader } from "@/components/shared/PageHeader";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ExpensesForm } from "@/modules/expenses/components/ExpensesForm";
import { ReorderReport } from "@/modules/reports/components/ReorderReport";
import { DayEndReport } from "@/modules/reports/components/DayEndReport";
import { LedgerView } from "@/modules/reports/components/LedgerView";
import { DayExpensesReport, PurchaseReport, StockReport } from "@/modules/reports/components/StockReports";

export default function Page() {
  return (
    <>
      <PageHeader title="Ledger" description="Sales and profit for any period, stock on hand, purchases and the shop's expenses. Cancelled bills are not counted." />
      <Tabs defaultValue="ledger">
        <TabsList className="mb-4"><TabsTrigger value="ledger">Ledger</TabsTrigger><TabsTrigger value="dayend">Day end</TabsTrigger><TabsTrigger value="stock">Stock</TabsTrigger><TabsTrigger value="reorder">Reorder</TabsTrigger><TabsTrigger value="purchases">Purchases</TabsTrigger><TabsTrigger value="daily">Expenses per day</TabsTrigger><TabsTrigger value="expenses">Add Expenses</TabsTrigger></TabsList>
        <TabsContent value="ledger"><LedgerView /></TabsContent>
        <TabsContent value="dayend"><DayEndReport /></TabsContent>
        <TabsContent value="reorder"><ReorderReport /></TabsContent>
        <TabsContent value="stock"><StockReport /></TabsContent>
        <TabsContent value="purchases"><PurchaseReport /></TabsContent>
        <TabsContent value="daily"><DayExpensesReport /></TabsContent>
        <TabsContent value="expenses"><ExpensesForm /></TabsContent>
      </Tabs>
    </>
  );
}
