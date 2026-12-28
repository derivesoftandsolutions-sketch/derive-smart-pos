import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from django.http import FileResponse

from . import conf, images, service
from .models import Category, Product, ProductImage
from .service import CatalogError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _actor(request):
    return getattr(request, "dsp_user", None)  # set by the host's sign-in middleware; None when it is switched off


def _error(exc: CatalogError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _missing(what: str) -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": f"That {what} does not exist."}, status=404)


def _int(request, name: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(request.GET.get(name, default))))
    except ValueError:
        return default


def _with_cost(request) -> bool:
    """Purchase price and profit are for people who edit products; a cashier's view leaves them out. (Sign-in off, as in tests: shown.)"""
    user = getattr(request, "dsp_user", None)
    return user is None or user.can("catalog.edit")


def _fetch(model, pk):
    return model.objects.filter(pk=pk).first() if service.valid_id(pk) else None


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse({"settings": service.get_settings(), "units": conf.units()})
    try:
        return JsonResponse({"ok": True, "settings": service.update_settings(_actor(request), _body(request), _ip(request))})
    except CatalogError as exc:
        return _error(exc)


@require_http_methods(["GET", "POST"])
def categories(request):
    if request.method == "GET":
        return JsonResponse({"categories": [service.category_dict(c) for c in service.list_categories()]})
    try:
        cat = service.create_category(_actor(request), _body(request).get("name"), _ip(request))
    except CatalogError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "category": service.category_dict(cat)}, status=201)


@require_http_methods(["PATCH"])
def category_detail(request, category_id):
    cat = _fetch(Category, category_id)
    if cat is None:
        return _missing("category")
    try:
        cat = service.update_category(_actor(request), cat, _body(request), _ip(request))
    except CatalogError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "category": service.category_dict(cat)})


@require_http_methods(["GET", "POST"])
def products(request):
    if request.method == "GET":
        rows, total = service.list_products(
            q=request.GET.get("q", "").strip()[:80], category=request.GET.get("category", ""), brand=request.GET.get("brand", ""),
            active=request.GET.get("active", "1"), low=request.GET.get("low") == "1", barcode=request.GET.get("barcode", "").strip(),
            limit=_int(request, "limit", 50, 1, 200), offset=_int(request, "offset", 0, 0, 10_000_000))
        level, units = service.get_settings()["low_stock_default"] * 1000, conf.units(include_hidden=True)
        return JsonResponse({"products": [service.product_dict(p, level, units, _with_cost(request)) for p in rows], "total": total})
    try:
        p = service.create_product(_actor(request), _body(request), _ip(request))
    except CatalogError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "product": service.product_dict(p, with_cost=_with_cost(request))}, status=201)


@require_http_methods(["GET", "PATCH"])
def product_detail(request, product_id):
    p = _fetch(Product, product_id)
    if p is None:
        return _missing("product")
    if request.method == "PATCH":
        try:
            p = service.update_product(_actor(request), p, _body(request), _ip(request))
        except CatalogError as exc:
            return _error(exc)
    return JsonResponse({"ok": True, "product": service.product_dict(p, with_cost=_with_cost(request))})


@require_POST
def product_stock(request, product_id):
    p = _fetch(Product, product_id)
    if p is None:
        return _missing("product")
    body = _body(request)
    reason = body.get("reason") if isinstance(body.get("reason"), str) else ""
    note = body.get("note", "")
    try:
        move = service.adjust_stock(_actor(request), p, body.get("change"), reason, note, _ip(request))
    except CatalogError as exc:
        return _error(exc)
    p.refresh_from_db()
    return JsonResponse({"ok": True, "movement": service.movement_dict(move), "product": service.product_dict(p, with_cost=_with_cost(request))}, status=201)


@require_POST
def product_barcode(request, product_id):
    p = _fetch(Product, product_id)
    if p is None:
        return _missing("product")
    try:
        p = service.generate_barcode(_actor(request), p, _ip(request))
    except CatalogError as exc:
        return _error(exc)
    return JsonResponse({"ok": True, "product": service.product_dict(p, with_cost=_with_cost(request))}, status=201)


@require_GET
def product_movements(request, product_id):
    p = _fetch(Product, product_id)
    if p is None:
        return _missing("product")
    rows = p.movements.all()[:_int(request, "limit", 50, 1, 200)]
    return JsonResponse({"movements": [service.movement_dict(m) for m in rows]})


def _image_error(exc) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


@require_POST
def product_images(request, product_id):
    p = _fetch(Product, product_id)
    if p is None:
        return _missing("product")
    try:
        images.add_image(_actor(request), p, request.FILES.get("file"), _ip(request))
    except images.ImageError as exc:
        return _image_error(exc)
    p = Product.objects.prefetch_related("images").get(pk=p.pk)
    return JsonResponse({"ok": True, "product": service.product_dict(p, with_cost=_with_cost(request))}, status=201)


@require_http_methods(["PATCH", "DELETE"])
def image_detail(request, image_id):
    img = _fetch(ProductImage, image_id)
    if img is None:
        return _missing("picture")
    pid = img.product_id
    if request.method == "DELETE":
        images.remove_image(_actor(request), img, _ip(request))
    elif _body(request).get("primary") is True:
        images.make_primary(_actor(request), img, _ip(request))
    else:
        return JsonResponse({"ok": False, "code": "BAD_VALUE", "message": "Only making a picture primary can be changed."}, status=400)
    p = Product.objects.prefetch_related("images").get(pk=pid)
    return JsonResponse({"ok": True, "product": service.product_dict(p, with_cost=_with_cost(request))})


@require_GET
def image_file(request, image_id, variant):
    img = _fetch(ProductImage, image_id)
    if img is None:
        return _missing("picture")
    path = conf.media_root() / (img.thumb_path if variant == "thumb" else img.path)
    if not path.is_file():
        return _missing("picture")
    resp = FileResponse(open(path, "rb"), content_type="image/webp")
    resp["Cache-Control"] = "private, max-age=86400"  # a picture's address never changes; a new picture gets a new id
    return resp
