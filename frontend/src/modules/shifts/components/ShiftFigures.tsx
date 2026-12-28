import { rupees } from "@/lib/utils";
import type { Shift } from "../types";

const Row = ({ label, value, strong, sub }: { label: string; value: string; strong?: boolean; sub?: boolean }) => (
  <div className={`flex justify-between gap-3 py-1 ${strong ? "border-t pt-2 text-base font-bold" : "text-sm"} ${sub ? "pl-3 text-muted-foreground" : ""}`}><span>{label}</span><span>{value}</span></div>
);

/** How the drawer's expected cash is made up. Used for the open shift and for a closed one. */
export function ShiftFigures({ shift }: { shift: Shift }) {
  const f = shift.figures;
  if (!f) return null;
  const other = f.sales.upi + f.sales.card;
  return (
    <div className="max-w-md" data-testid="shift-figures">
      <Row label="Float at the start" value={rupees(shift.opening_paise)} />
      <Row label={`Cash sales (${f.bills} bill${f.bills === 1 ? "" : "s"} in all)`} value={`+ ${rupees(f.sales.cash)}`} />
      {f.payments.cash > 0 && <Row label="Customers paid their udhaar in cash" value={`+ ${rupees(f.payments.cash)}`} />}
      {f.moves_in_paise > 0 && <Row label="Cash put in" value={`+ ${rupees(f.moves_in_paise)}`} />}
      {f.cancelled.cash > 0 && <Row label="Cash given back for cancelled bills" value={`- ${rupees(f.cancelled.cash)}`} />}
      {f.refunds.cash > 0 && <Row label={`Cash refunded on returns (${f.returns})`} value={`- ${rupees(f.refunds.cash)}`} />}
      {f.moves_out_paise > 0 && <Row label="Cash taken out" value={`- ${rupees(f.moves_out_paise)}`} />}
      <Row label="Should be in the drawer" value={rupees(shift.expected_paise ?? f.expected_paise)} strong />
      {(other > 0 || f.udhaar_paise > 0) && <p className="mt-2 text-xs text-muted-foreground">Not in the drawer: UPI {rupees(f.sales.upi)}, card {rupees(f.sales.card)}, udhaar {rupees(f.udhaar_paise)}.</p>}
    </div>
  );
}
