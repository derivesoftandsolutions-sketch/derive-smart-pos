export type Role = "admin" | "manager" | "cashier" | "developer";

export interface User {
  id: string;
  email: string;
  display_name: string;
  role: Role;
  is_active: boolean;
  is_owner: boolean;
  cashier_no: number | null;
  can_cancel_bill: boolean;
  has_pin: boolean;
  must_change_password: boolean;
  locked: boolean;
  last_login_at: string | null;
  created_at: string;
  permissions: string[];
}

export interface SessionInfo {
  needs_setup: boolean;
  auth_enforced: boolean;
  developer_mode: boolean;
  user: User | null;
}

export interface Category { id: string; name: string; is_active: boolean; product_count: number }

export interface Product {
  id: string; code: string; barcode: string; name: string;
  category_id: string; category_name: string; brand_id: string; brand_name: string;
  unit: string; unit_decimals: number; price_paise: number; tax_inclusive: boolean;
  tax_id: string; tax_name: string; gst_rate_bp: number; gst_rate: string; hsn: string;
  track_stock: boolean; stock: string; stock_milli: number; reorder: string;
  low_stock: boolean; out_of_stock: boolean; is_active: boolean;
  images: ProductImage[]; image_url: string;
  mrp_paise: number | null; discount_bp: number;
  cost_paise: number | null; margin_paise: number | null; // cost and margin are empty for a cashier
}

export interface ProductImage { id: string; is_primary: boolean; url: string; thumb_url: string }

export interface Movement { id: number; change: string; balance: string; reason: string; note: string; by: string; at: string }
