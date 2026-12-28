"use client";
import { useEffect } from "react";
import { formatQtyMilli, lineGross } from "@/lib/billing";
import { rupees } from "@/lib/utils";
import { usePos } from "@/store/pos.store";
import { useStore } from "@/modules/store/api";
import { kgText } from "@/modules/scales/logic";
import { useScale } from "@/modules/scales/scale.store";
import { publish } from "./channel";

/** Billing screen: keep the customer screen in step with the bill and the scale. */
export function useDisplayFeed(totalPaise: number, discountPaise: number) {
  const lines = usePos((s) => s.lines);
  const shop = useStore().data?.name ?? "";
  const { status, grams, stable, simulating } = useScale();
  const live = status === "connected" || simulating;
  useEffect(() => {
    publish({
      shop,
      lines: lines.map((l) => ({ name: l.product.name, qty: `${formatQtyMilli(l.qtyMilli)} ${l.product.unit}`, amount: rupees(lineGross(l.product.price_paise, l.qtyMilli)) })),
      total: lines.length ? rupees(totalPaise) : "",
      discount: discountPaise > 0 ? rupees(discountPaise) : "",
      weight: live ? { text: kgText(grams), stable } : null,
      ...(lines.length ? { thanks: "" } : {}),
    });
  }, [lines, totalPaise, discountPaise, shop, live, grams, stable]);
}
