export interface InvoiceLine {
  name: string; code: string; hsn: string; unit: string; qty: string; qty_milli: number; price_paise: number; tax_bp: number; tax_inclusive: boolean;
  gross_paise: number; discount_paise: number; tax_paise: number; total_paise: number; cost_paise?: number | null;
}

export interface ShopSnapshot { name: string; address: string; gstin: string; phone: string; state_code: string; footer: string; terms: string; upi_id: string; place: string }

export interface Invoice {
  id: string; number: string; status: "active" | "cancelled"; created_at: string; cashier_name: string;
  subtotal_paise: number; discount_paise: number; tax_paise: number; total_paise: number;
  offer_discount_paise: number; offers: { id: string; name: string; amount_paise: number }[]; coupon_code: string; gifts: { id: string; name: string; qty: number; trigger?: "qty" | "spend"; min_bill_paise?: number; worth_paise?: number }[];
  pay_method: "cash" | "upi" | "card" | "credit" | "wallet" | "giftcard"; wallet_paise?: number; gift_paise?: number; gift_code?: string; cash_given_paise: number | null; change_paise: number | null;
  customer_name: string; customer_phone: string; customer_email?: string; customer_gstin?: string; place_of_supply?: string; loyalty?: { earned?: number; redeemed?: number; discount_paise?: number; balance?: number }; customer_id?: string | null; credit_paise: number; paid_paise: number; shop: ShopSnapshot;
  cancelled_at: string | null; cancelled_by: string; cancel_reason: string;
  lines?: InvoiceLine[];
  profit_paise?: number; profit_unknown_lines?: number; // only for people who may see purchase prices
}

export interface InvoiceFilters { q: string; status: string; from: string; to: string; offset: number }
export interface SalesSettings { invoice_prefix: string; invoice_prefix_shared: boolean; invoice_digits: number; next_number: string }
