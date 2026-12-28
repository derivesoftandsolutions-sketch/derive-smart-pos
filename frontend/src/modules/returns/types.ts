export type RefundMethod = "cash" | "upi" | "card" | "credit";
export interface ReturnLineView { line_id: number; product_id: string; name: string; code: string; unit: string; sold: string; returned: string; left: string; left_milli: number; price_paise: number; line_total_paise: number }
export interface ReturnableBill {
  invoice_id: string; number: string; created_at: string; total_paise: number; pay_method: string; customer_id: string | null; customer_name: string; customer_phone: string; credit_paise: number; wallet_paise?: number; gift_paise?: number;
  can_return: boolean; blocked_reason: string; lines: ReturnLineView[];
}
export interface CreditNoteLine { name: string; code: string; hsn: string; unit: string; qty: string; price_paise: number; tax_bp: number; gross_paise: number; discount_paise: number; tax_paise: number; total_paise: number; restocked: boolean }
export interface CreditNote {
  id: string; number: string; invoice_id: string; invoice_number: string; reason: string; refund_method: RefundMethod | ""; subtotal_paise: number; discount_paise: number; tax_paise: number;
  total_paise: number; refund_paise: number; dues_paise: number; wallet_back_paise?: number; gift_back_paise?: number; customer_name: string; customer_phone: string; actor_name: string; created_at: string; lines?: CreditNoteLine[];
}
export interface NewReturn { invoice_id: string; reason: string; refund_method: RefundMethod | ""; items: { line_id: number; qty: string; restock: boolean }[] }
export interface ReturnsSettings { return_days: number }
