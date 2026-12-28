"""Product pictures: checked, shrunk to WEBP, stored under the media folder. At most MAX_IMAGES per product, one primary."""
import io
import uuid

from django.db import transaction
from PIL import Image, ImageOps, UnidentifiedImageError

from . import conf
from .models import Product, ProductImage

MAX_IMAGES = 3
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000
FULL_PX, THUMB_PX = 1200, 240
ALLOWED = {"JPEG", "PNG", "WEBP"}


class ImageError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _encode(img: Image.Image, px: int) -> bytes:
    copy = img.copy()
    copy.thumbnail((px, px))
    out = io.BytesIO()
    copy.save(out, "WEBP", quality=82, method=4)
    return out.getvalue()


def _read(upload) -> Image.Image:
    if upload is None:
        raise ImageError("NO_FILE", "Choose a picture to upload.")
    if upload.size > MAX_BYTES:
        raise ImageError("TOO_BIG", "The picture is larger than 5 MB.")
    try:
        img = Image.open(upload)
        if img.format not in ALLOWED:
            raise ImageError("BAD_IMAGE", "Use a JPG, PNG or WEBP picture.")
        if img.width * img.height > MAX_PIXELS:
            raise ImageError("TOO_BIG", "That picture has too many pixels. Use a smaller one.")
        img = ImageOps.exif_transpose(img)
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ImageError("BAD_IMAGE", "That file is not a picture we can read. Use a JPG, PNG or WEBP.") from None
    return img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")


def process(upload) -> tuple[bytes, bytes]:
    """Check a picture and return (full size, thumbnail) as WEBP bytes. For other modules that keep a picture (offers: gift pictures)."""
    img = _read(upload)
    return _encode(img, FULL_PX), _encode(img, THUMB_PX)


def _remove_files(*paths: str) -> None:
    for rel in paths:
        try:
            (conf.media_root() / rel).unlink(missing_ok=True)
        except OSError:
            conf.log.warning("could not remove %s", rel)


def add_image(actor, product: Product, upload, ip: str = "") -> ProductImage:
    img = _read(upload)
    iid = uuid.uuid4()
    rel = f"products/{product.id}/{iid}.webp"
    rel_thumb = f"products/{product.id}/{iid}_t.webp"
    with transaction.atomic():
        existing = list(ProductImage.objects.select_for_update().filter(product=product))
        if len(existing) >= MAX_IMAGES:
            raise ImageError("IMAGE_LIMIT", f"A product can have {MAX_IMAGES} pictures. Remove one first.", 409)
        folder = conf.media_root() / "products" / str(product.id)
        folder.mkdir(parents=True, exist_ok=True)
        (conf.media_root() / rel).write_bytes(_encode(img, FULL_PX))
        (conf.media_root() / rel_thumb).write_bytes(_encode(img, THUMB_PX))
        row = ProductImage.objects.create(id=iid, product=product, path=rel, thumb_path=rel_thumb, is_primary=not existing,
                                          position=max((e.position for e in existing), default=-1) + 1)
    conf.audit("product.image_added", actor=actor, target_type="product", target_id=product.id, detail={"name": product.name, "primary": row.is_primary}, ip=ip)
    return row


def make_primary(actor, image: ProductImage, ip: str = "") -> None:
    with transaction.atomic():
        ProductImage.objects.filter(product_id=image.product_id).update(is_primary=False)
        ProductImage.objects.filter(pk=image.pk).update(is_primary=True)
    conf.audit("product.image_primary", actor=actor, target_type="product", target_id=image.product_id, detail={"image": str(image.pk)}, ip=ip)


def remove_image(actor, image: ProductImage, ip: str = "") -> None:
    product_id, was_primary, paths = image.product_id, image.is_primary, (image.path, image.thumb_path)
    with transaction.atomic():
        image.delete()
        if was_primary:
            nxt = ProductImage.objects.filter(product_id=product_id).order_by("position").first()
            if nxt:
                ProductImage.objects.filter(pk=nxt.pk).update(is_primary=True)
    _remove_files(*paths)
    conf.audit("product.image_removed", actor=actor, target_type="product", target_id=product_id, detail={"image": str(image.pk)}, ip=ip)


def image_dicts(product: Product) -> list[dict]:
    rows = sorted(product.images.all(), key=lambda r: (not r.is_primary, r.position))
    return [{"id": str(r.id), "is_primary": r.is_primary, "url": f"/api/catalog/images/{r.id}/file/", "thumb_url": f"/api/catalog/images/{r.id}/thumb/"} for r in rows]
