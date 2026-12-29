"use client";
import Link from "next/link";
import { AlertTriangle } from "lucide-react";
import { useAuth } from "@/store/auth.store";
import { useOilSettings } from "../api";
import { useMaterialAlerts } from "../packApi";

/** A dashboard warning when bottles or cans are running low. Shows nothing when all is well or the oil mill is off. */
export function PackingAlertCard() {
  const { can } = useAuth();
  const s = useOilSettings(can("oilmill.manage"));
  const alerts = useMaterialAlerts(!!s.data?.enabled);
  const items = alerts.data?.items ?? [];
  if (!s.data?.enabled || items.length === 0) return null;
  return (
    <Link href="/admin/packing-materials" className="flex items-start gap-3 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900" data-testid="packing-alert">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <span><b>Packing material is running low:</b> {items.slice(0, 4).map((m) => `${m.name} (${m.stock} left)`).join(", ")}{items.length > 4 && ` and ${items.length - 4} more`}</span>
    </Link>
  );
}
