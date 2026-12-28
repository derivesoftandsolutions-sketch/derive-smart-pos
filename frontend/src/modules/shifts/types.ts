export interface ByMethod { cash: number; upi: number; card: number }
export interface ShiftFigures {
  bills: number; bills_total_paise: number; sales: ByMethod; udhaar_paise: number; cancelled: ByMethod; payments: ByMethod; refunds: ByMethod; returns: number;
  wallet_paise?: number; gift_paise?: number; cancelled_count?: number; gift_sold?: ByMethod; gift_refunded?: ByMethod;   // absent on a shift read from an older server
  moves_in_paise: number; moves_out_paise: number; expected_paise: number;
}
export interface CashMove { id: number; kind: "in" | "out"; amount_paise: number; reason: string; at: string }
export interface Shift {
  id: string; user_id: string; user_name: string; status: "open" | "closed"; opening_paise: number; opened_at: string; closed_at: string | null;
  expected_paise: number | null; counted_paise: number | null; difference_paise: number | null; verdict: "exact" | "short" | "extra" | null; close_note: string;
  figures?: ShiftFigures; moves?: CashMove[];
}
export interface ShiftsSettings { note_over_paise: number; require_shift: boolean }
