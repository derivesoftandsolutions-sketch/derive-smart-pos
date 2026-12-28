"use client";
import { useRef, useState } from "react";
import { ImagePlus, Star, X } from "lucide-react";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

export interface PickerImage { id: string; url: string; primary: boolean }

interface Props {
  images: PickerImage[];
  onAdd: (files: File[]) => void;
  onRemove: (id: string) => void;
  onMakePrimary: (id: string) => void;
  max?: number;
  maxMb?: number;
  busy?: boolean;
  disabled?: boolean;
  single?: boolean;      // one picture of a thing that has no "primary" (a gift): one big tile, no primary mark
  alt?: string;
}

const TYPES = ["image/jpeg", "image/png", "image/webp"];

/**
 * The one picture picker of the app: choose or drop pictures, mark one as primary, remove them.
 * It only shows and reports; the parent decides what to do (upload now, or keep until the record is saved).
 */
export function ImagePicker({ images, onAdd, onRemove, onMakePrimary, max = 3, maxMb = 5, busy = false, disabled = false, single = false, alt = "Product" }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const room = max - images.length;

  function take(list: FileList | null) {
    const files = Array.from(list ?? []);
    if (!files.length) return;
    const good = files.filter((f) => {
      if (!TYPES.includes(f.type)) { toast.error(`${f.name}: use a JPG, PNG or WEBP picture.`); return false; }
      if (f.size > maxMb * 1024 * 1024) { toast.error(`${f.name} is larger than ${maxMb} MB.`); return false; }
      return true;
    });
    if (good.length > room) toast.error(`Only ${max} pictures are allowed.`);
    if (good.slice(0, room).length) onAdd(good.slice(0, room));
    if (input.current) input.current.value = "";
  }

  return (
    <div className="space-y-2">
      <div className={cn("grid gap-3", single ? "w-36 grid-cols-1" : "grid-cols-3")}>
        {images.map((img) => (
          <div key={img.id} className="group relative aspect-square overflow-hidden rounded-lg border bg-muted">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={img.url} alt={alt} className="h-full w-full object-cover" />
            {single ? null : img.primary
              ? <span className="absolute left-1 top-1 rounded bg-primary px-1.5 py-0.5 text-[11px] font-medium text-primary-foreground">Primary</span>
              : <Button type="button" size="sm" variant="secondary" disabled={disabled || busy} className="absolute bottom-1 left-1 h-7 px-2 text-xs" onClick={() => onMakePrimary(img.id)}><Star className="mr-1 h-3 w-3" />Make primary</Button>}
            <Button type="button" size="icon" variant="secondary" disabled={disabled || busy} aria-label="Remove picture" className="absolute right-1 top-1 h-7 w-7" onClick={() => onRemove(img.id)}><X className="h-4 w-4" /></Button>
          </div>
        ))}
        {room > 0 && (
          <button
            type="button" disabled={disabled || busy} onClick={() => input.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files); }}
            className={cn("flex aspect-square flex-col items-center justify-center gap-1 rounded-lg border-2 border-dashed text-sm text-muted-foreground transition-colors hover:bg-muted disabled:opacity-50", over && "border-primary bg-muted")}
          >
            <ImagePlus className="h-6 w-6" />{busy ? "Uploading…" : "Add picture"}
          </button>
        )}
      </div>
      <input ref={input} type="file" accept={TYPES.join(",")} multiple={room > 1} className="sr-only" data-testid="image-input" onChange={(e) => take(e.target.files)} />
      <p className="text-xs text-muted-foreground">{single ? `JPG, PNG or WEBP, up to ${maxMb} MB.` : `Up to ${max} pictures, JPG, PNG or WEBP, ${maxMb} MB each. The first one is primary.`}</p>
    </div>
  );
}
