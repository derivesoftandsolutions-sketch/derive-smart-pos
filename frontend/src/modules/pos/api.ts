import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { get } from "@/lib/api";
import { usePos } from "@/store/pos.store";
import type { Product } from "@/types";
import { findByScan, useCatalogSettings } from "@/modules/catalog/api";
import { parseScaleLabel } from "@/modules/scales/labels";
import { kgText, qtyFromGrams } from "@/modules/scales/logic";

export const POS_LIMIT = 60;

/** Products for the billing screen: only active ones, searched on the server. */
export function usePosProducts(q: string, category: string) {
  const params = new URLSearchParams({ q, limit: String(POS_LIMIT), active: "1" });
  if (category) params.set("category", category);
  return useQuery({
    queryKey: ["products", "pos", params.toString()],
    queryFn: () => get<{ products: Product[]; total: number }>(`/catalog/products/?${params}`),
    placeholderData: keepPreviousData,
  });
}

/** Add a product to the bill, unless the stock does not cover it. Returns whether it was added. */
export function useAddToCart() {
  const settings = useCatalogSettings();
  return (p: Product, qtyMilli = 1000): boolean => {
    const inCart = usePos.getState().lines.find((l) => l.product.id === p.id)?.qtyMilli ?? 0;
    if (p.track_stock && !settings.data?.allow_negative_stock && inCart + qtyMilli > p.stock_milli) {
      toast.error(p.stock_milli <= 0 ? `${p.name} is out of stock.` : `Only ${p.stock} ${p.unit} of ${p.name} in stock.`);
      return false;
    }
    usePos.getState().add(p, qtyMilli);
    return true;
  };
}

export interface ScanResult { ok: boolean; message: string }

/** What a scanner read: find the product and put it on the bill. */
export function useScanToCart() {
  const add = useAddToCart();
  return async (code: string): Promise<ScanResult> => {
    try {
      const found = await findByScan(code.trim(), true);
      if (!found) {                                                      // a label from our scale? the pack's weight comes with it
        const lab = parseScaleLabel(code);
        const product = lab ? await findByScan(lab.code, true) : undefined;
        const qty = lab && product ? qtyFromGrams(product.unit, lab.grams) : null;
        if (lab && product && qty !== null) return add(product, qty) ? { ok: true, message: `Added: ${product.name} ${kgText(lab.grams)}` } : { ok: false, message: `${product.name} could not be added.` };
        if (lab && !product) return { ok: false, message: `No product has the code ${lab.code} from this label.` };
      }
      if (!found) return { ok: false, message: `No product has the code ${code.trim()}.` };
      return add(found) ? { ok: true, message: `Added: ${found.name}` } : { ok: false, message: `${found.name} could not be added.` };
    } catch {
      return { ok: false, message: "Could not look that code up." };
    }
  };
}
