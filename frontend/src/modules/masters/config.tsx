import { Badge } from "@/components/ui/badge";
import type { Currency, MasterKind, MasterRow, Tax, Unit } from "./types";

export interface FieldDef {
  name: string;
  label: string;
  type: "text" | "select" | "switch";
  placeholder?: string;
  help?: string;
  options?: { value: string; label: string }[]; // for "select"
  lockedOnEdit?: boolean;
  initial?: string | boolean;
  required?: boolean;
}

export interface MasterConfig {
  kind: MasterKind;
  title: string;
  singular: string;
  route: string; // /admin/<route>
  description: string;
  writePermission: string; // who may add or change
  columns: { header: string; cell: (row: MasterRow) => React.ReactNode; className?: string }[];
  fields: FieldDef[];
  toForm: (row: MasterRow) => Record<string, string | boolean>;
}

const DECIMALS = [0, 1, 2, 3].map((n) => ({ value: String(n), label: n === 0 ? "0 (whole numbers)" : `${n}` }));

export const MASTERS: Record<MasterKind, MasterConfig> = {
  brands: {
    kind: "brands", title: "Brand", singular: "brand", route: "brand", writePermission: "masters.edit",
    description: "Brands you stock. Hiding a brand keeps old bills intact.",
    columns: [{ header: "Name", cell: (r) => (r as { name: string }).name }],
    fields: [{ name: "name", label: "Brand name", type: "text", required: true }],
    toForm: (r) => ({ name: (r as { name: string }).name }),
  },
  units: {
    kind: "units", title: "Unit", singular: "unit", route: "unit", writePermission: "masters.edit",
    description: "How goods are counted or weighed. Decimals decides what quantities are allowed (pieces 0, kilograms 3).",
    columns: [
      { header: "Code", cell: (r) => (r as Unit).code },
      { header: "Name", cell: (r) => (r as Unit).name },
      { header: "Decimals", cell: (r) => (r as Unit).decimals, className: "text-right" },
    ],
    fields: [
      { name: "code", label: "Code", type: "text", placeholder: "kg", help: "1 to 8 letters. It cannot be changed later.", lockedOnEdit: true, required: true },
      { name: "name", label: "Name", type: "text", placeholder: "Kilogram", required: true },
      { name: "decimals", label: "Decimals in a quantity", type: "select", options: DECIMALS, initial: "0" },
    ],
    toForm: (r) => ({ code: (r as Unit).code, name: (r as Unit).name, decimals: String((r as Unit).decimals) }),
  },
  taxes: {
    kind: "taxes", title: "Tax", singular: "tax rate", route: "tax", writePermission: "masters.settings",
    description: "GST rates you can put on products. The HSN code is optional.",
    columns: [
      { header: "Name", cell: (r) => (r as Tax).name },
      { header: "Rate", cell: (r) => `${(r as Tax).rate}%`, className: "text-right" },
      { header: "HSN", cell: (r) => (r as Tax).hsn || "–" },
    ],
    fields: [
      { name: "name", label: "Name", type: "text", placeholder: "GST 5%", required: true },
      { name: "rate", label: "Rate (%)", type: "text", placeholder: "5", help: "Up to two decimals, like 2.5.", required: true },
      { name: "hsn", label: "HSN code (optional)", type: "text", placeholder: "1512", help: "4, 6 or 8 digits." },
    ],
    toForm: (r) => ({ name: (r as Tax).name, rate: (r as Tax).rate, hsn: (r as Tax).hsn }),
  },
  currencies: {
    kind: "currencies", title: "Currency", singular: "currency", route: "currency", writePermission: "masters.settings",
    description: "The default currency is used on every bill.",
    columns: [
      { header: "Code", cell: (r) => (r as Currency).code },
      { header: "Symbol", cell: (r) => (r as Currency).symbol },
      { header: "Name", cell: (r) => <>{(r as Currency).name} {(r as Currency).is_default && <Badge variant="secondary">Default</Badge>}</> },
    ],
    fields: [
      { name: "code", label: "Code", type: "text", placeholder: "INR", help: "3 letters.", required: true },
      { name: "symbol", label: "Symbol", type: "text", placeholder: "₹", required: true },
      { name: "name", label: "Name", type: "text", placeholder: "Indian Rupee", required: true },
      { name: "decimals", label: "Decimals", type: "select", options: DECIMALS.slice(0, 4), initial: "2" },
      { name: "is_default", label: "Use as the default currency", type: "switch", initial: false },
    ],
    toForm: (r) => ({ code: (r as Currency).code, symbol: (r as Currency).symbol, name: (r as Currency).name, decimals: String((r as Currency).decimals), is_default: (r as Currency).is_default }),
  },
};
