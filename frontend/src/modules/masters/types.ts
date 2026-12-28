export type MasterKind = "brands" | "units" | "taxes" | "currencies";

export interface Brand { id: string; name: string; is_active: boolean }
export interface Unit { id: string; code: string; name: string; decimals: number; is_active: boolean }
export interface Tax { id: string; name: string; rate_bp: number; rate: string; hsn: string; is_active: boolean }
export interface Currency { id: string; code: string; symbol: string; name: string; decimals: number; is_default: boolean; is_active: boolean }

export type MasterRow = Brand | Unit | Tax | Currency;
