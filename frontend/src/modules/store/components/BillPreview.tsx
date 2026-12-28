import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { Store } from "../api";

/** How the top and bottom of a bill will read, from the details typed so far. */
export function BillPreview({ store }: { store: Pick<Store, "name" | "address" | "city" | "state_name" | "pincode" | "phone" | "gstin" | "footer" | "terms"> }) {
  const place = [store.city, store.state_name, store.pincode].filter(Boolean).join(", ");
  return (
    <Card>
      <CardHeader><CardTitle className="text-base">Bill preview</CardTitle></CardHeader>
      <CardContent>
        <div className="mx-auto max-w-xs space-y-1 rounded-md border bg-white p-4 text-center font-mono text-xs text-black" data-testid="bill-preview">
          <p className="text-sm font-bold">{store.name || "Your shop name"}</p>
          {store.address && <p className="whitespace-pre-line">{store.address}</p>}
          {place && <p>{place}</p>}
          {store.phone && <p>Ph: {store.phone}</p>}
          {store.gstin && <p>GSTIN: {store.gstin}</p>}
          <p className="py-2 text-muted-foreground">· · · items and totals · · ·</p>
          {store.terms && <p className="whitespace-pre-line text-left text-[10px]">{store.terms}</p>}
          {store.footer && <p className="pt-1 font-bold">{store.footer}</p>}
        </div>
      </CardContent>
    </Card>
  );
}
