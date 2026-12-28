"use client";
import { ImagePicker, type PickerImage } from "@/components/shared/ImagePicker";
import type { Product } from "@/types";
import { useProductImages } from "../api";

/** Pictures of a saved product: every change goes to the server at once. */
export function ProductImages({ product, canEdit }: { product: Product; canEdit: boolean }) {
  const { add, primary, remove } = useProductImages(product.id);
  const items: PickerImage[] = product.images.map((i) => ({ id: i.id, url: i.thumb_url, primary: i.is_primary }));
  async function addAll(files: File[]) {
    for (const f of files) { try { await add.mutateAsync(f); } catch { return; } } // the error toast was shown by the hook
  }
  return (
    <ImagePicker images={items} disabled={!canEdit} busy={add.isPending || primary.isPending || remove.isPending}
      onAdd={addAll} onRemove={(id) => remove.mutate(id)} onMakePrimary={(id) => primary.mutate(id)} />
  );
}
