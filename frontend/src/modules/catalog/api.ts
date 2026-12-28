import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ApiError, del, get, patch, post, upload } from "@/lib/api";
import type { Category, Movement, Product } from "@/types";

export interface ProductFilters { q: string; category: string; brand: string; low: boolean; hidden: boolean; offset: number }
export const PAGE_SIZE = 25;

const fail = (e: unknown) => toast.error(e instanceof ApiError ? e.message : "Something went wrong.");

export function useProducts(f: ProductFilters) {
  const params = new URLSearchParams({ q: f.q, limit: String(PAGE_SIZE), offset: String(f.offset), active: f.hidden ? "all" : "1" });
  if (f.category) params.set("category", f.category);
  if (f.brand) params.set("brand", f.brand);
  if (f.low) params.set("low", "1");
  return useQuery({ queryKey: ["products", "list", params.toString()], queryFn: () => get<{ products: Product[]; total: number }>(`/catalog/products/?${params}`) });
}

export function useProduct(id?: string) {
  return useQuery({ queryKey: ["products", "item", id], enabled: !!id, queryFn: async () => (await get<{ product: Product }>(`/catalog/products/${id}/`)).product });
}

export function useSaveProduct(id?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => (id ? patch<{ product: Product }>(`/catalog/products/${id}/`, body) : post<{ product: Product }>("/catalog/products/", body)),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["products"] }),
    onError: fail,
  });
}

export function useToggleProduct() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: Product) => patch(`/catalog/products/${p.id}/`, { is_active: !p.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["products"] }),
    onError: fail,
  });
}

export function useMovements(id: string) {
  return useQuery({ queryKey: ["products", "movements", id], queryFn: async () => (await get<{ movements: Movement[] }>(`/catalog/products/${id}/movements/?limit=20`)).movements });
}

export function useAdjustStock(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { change: string; reason: string; note: string }) => post(`/catalog/products/${id}/stock/`, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["products"] }),
    onError: fail,
  });
}

export function useCategories(active: "1" | "all" = "all") {
  return useQuery({ queryKey: ["categories", active], queryFn: async () => (await get<{ categories: Category[] }>("/catalog/categories/")).categories.filter((c) => active === "all" || c.is_active) });
}

export function useSaveCategory() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: Record<string, unknown> }) => (id ? patch(`/catalog/categories/${id}/`, body) : post("/catalog/categories/", body)),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["categories"] }),
    onError: fail,
  });
}

/** The text a product's QR / scanner code carries: its barcode, else its item code. */
export const scanCode = (p: Pick<Product, "barcode" | "code">) => p.barcode || p.code;

export function useGenerateCode(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => post<{ product: Product }>(`/catalog/products/${id}/barcode/`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["products"] }),
    onError: fail,
  });
}

/** Find the product a scanner just read (matches barcode or item code). */
export async function findByScan(code: string, activeOnly = false): Promise<Product | undefined> {
  const r = await get<{ products: Product[] }>(`/catalog/products/?barcode=${encodeURIComponent(code)}&active=${activeOnly ? "1" : "all"}&limit=2`);
  return r.products[0];
}

export interface CatalogSettings {
  low_stock_default: number; allow_negative_stock: boolean; barcode_prefix: string;
  item_code_auto: boolean; item_code_prefix: string; item_code_prefix_shared: boolean; item_code_digits: number; next_item_code: string;
}

export function useCatalogSettings() {
  return useQuery({ queryKey: ["catalog-settings"], queryFn: async () => (await get<{ settings: CatalogSettings }>("/catalog/settings/")).settings });
}

export function useUpdateCatalogSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Partial<CatalogSettings>) => patch<{ settings: CatalogSettings }>("/catalog/settings/", body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["catalog-settings"] }),
    onError: fail,
  });
}

/** Picture calls for a saved product. Each returns the product with its fresh list of pictures. */
export function useProductImages(id: string) {
  const qc = useQueryClient();
  const done = () => qc.invalidateQueries({ queryKey: ["products"] });
  return {
    add: useMutation({ mutationFn: (file: File) => upload<{ product: Product }>(`/catalog/products/${id}/images/`, file), onSuccess: done, onError: fail }),
    primary: useMutation({ mutationFn: (imageId: string) => patch<{ product: Product }>(`/catalog/images/${imageId}/`, { primary: true }), onSuccess: done, onError: fail }),
    remove: useMutation({ mutationFn: (imageId: string) => del<{ product: Product }>(`/catalog/images/${imageId}/`), onSuccess: done, onError: fail }),
  };
}

/** Upload several files one after another (the first becomes primary). Returns how many failed. */
export async function uploadImages(productId: string, files: File[]): Promise<number> {
  let failed = 0;
  for (const f of files) {
    try { await upload(`/catalog/products/${productId}/images/`, f); } catch { failed += 1; }
  }
  return failed;
}
