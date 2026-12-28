"use client";
import { useState } from "react";
import { motion } from "framer-motion";
import { rupees } from "@/lib/utils";
import { fadeIn } from "@/lib/motion";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { PeriodFilter, type Period, periodOf, periodText } from "@/components/shared/PeriodFilter";
import { useBusiness } from "@/modules/store/api";
import { useLedger } from "../api";

const Row = ({ label, value, sign, strong, id }: { label: string; value: number; sign?: "-" | "="; strong?: boolean; id: string }) => (
  <div className={`flex items-center justify-between gap-3 py-1 text-sm ${strong ? "border-t pt-2 font-semibold" : ""}`}>
    <span className={strong ? "" : "text-muted-foreground"}>{sign && <span className="mr-1.5 inline-block w-3 text-center">{sign === "-" ? "−" : "="}</span>}{label}</span>
    <span data-testid={id}>{rupees(value)}</span>
  </div>
);

/**
 * The shop's profit or loss for a period you choose with the filter icon.
 * Sales (before GST) minus what the goods cost you (purchase price, or production cost for a manufacturer) is the gross profit;
 * the shop's expenses come off that to give the real profit or loss.
 */
export function ProfitLossCard() {
  const [period, setPeriod] = useState<Period>(periodOf("today"));
  const biz = useBusiness();
  const q = useLedger(period.from, period.to, "day");
  const t = q.data?.totals;
  const gross = t?.profit_paise ?? 0;
  const expenses = q.data?.expenses?.total_paise;
  const net = t?.net_profit_paise ?? gross;
  const loss = net < 0;
  return (
    <Card data-testid="pl-card">
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div><CardTitle className="text-base">Profit and loss</CardTitle><CardDescription data-testid="pl-period">{periodText(period)}</CardDescription></div>
        <PeriodFilter value={period} onChange={setPeriod} />
      </CardHeader>
      <CardContent>
        {!t ? <Skeleton className="h-40 w-full" /> : (
          <motion.div key={`${period.from}-${period.to}`} {...fadeIn}>
            <p className="text-sm text-muted-foreground">{loss ? "Loss" : "Profit"}{expenses !== undefined ? " after expenses" : ""}</p>
            <p className={`mb-3 text-3xl font-semibold ${loss ? "text-destructive" : "text-emerald-600"}`} data-testid="pl-net">{rupees(Math.abs(net))}</p>
            <Row id="pl-sales" label="Sales (before GST)" value={t.sales_paise ?? 0} />
            <Row id="pl-cost" label={`${biz.costLabel} of goods sold`} value={t.cost_paise ?? 0} sign="-" />
            <Row id="pl-gross" label={gross < 0 ? "Gross loss" : "Gross profit"} value={gross} sign="=" strong />
            {expenses !== undefined && <>
              <Row id="pl-expenses" label="Expenses" value={expenses} sign="-" />
              <Row id="pl-final" label={loss ? "Loss" : "Profit"} value={net} sign="=" strong />
            </>}
            {!!t.unknown_lines && <p className="mt-2 text-xs text-muted-foreground">{t.unknown_lines} item{t.unknown_lines > 1 ? "s" : ""} sold without a {biz.costWord} are left out. Enter it on the product to count them.</p>}
          </motion.div>
        )}
      </CardContent>
    </Card>
  );
}
