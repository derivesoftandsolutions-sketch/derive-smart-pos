import { formatQtyMilli } from "@/lib/billing";
import { usePos } from "@/store/pos.store";
import { usePreview } from "@/modules/offers/api";

/** What the shop's offers and the coupon take off the bill on screen. `pending` is true while the answer for the latest items is on its way. */
export function useBillPreview() {
  const lines = usePos((s) => s.lines);
  const coupon = usePos((s) => s.coupon);
  const q = usePreview(lines.map((l) => ({ product_id: l.product.id, qty: formatQtyMilli(l.qtyMilli) })), coupon);
  const empty = lines.length === 0;
  return {
    byProduct: (empty ? {} : q.data?.by_product) ?? {},
    applied: (empty ? [] : q.data?.applied) ?? [],
    coupon: empty ? null : q.data?.coupon ?? null,
    gifts: (empty ? [] : q.data?.gifts) ?? [],
    couponError: empty ? "" : q.data?.coupon_error ?? "",
    pending: !empty && (q.isFetching || q.isPending),
  };
}
