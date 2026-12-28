import json

from django.http import FileResponse, JsonResponse
from dsp_catalog.core import parse_qty
from dsp_catalog.django_app import conf as catalog_conf
from dsp_catalog.django_app.models import Product
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import conf, service
from .service import OffersError, coupon_dict, gift_dict, offer_dict


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _actor(request):
    return getattr(request, "dsp_user", None)


def _err(exc: OffersError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _locked():
    if conf.feature_allowed():
        return None
    return JsonResponse({"ok": False, "code": "FEATURE_LOCKED", "message": "Offers and coupons are not included in your plan."}, status=403)


def _missing(what: str) -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": f"That {what} does not exist."}, status=404)


@require_http_methods(["GET", "POST"])
def offers(request):
    if (locked := _locked()):
        return locked
    if request.method == "GET":
        return JsonResponse({"offers": [offer_dict(o) for o in service.list_offers()]})
    try:
        return JsonResponse({"ok": True, "offer": offer_dict(service.create_offer(_actor(request), _body(request), _ip(request)))}, status=201)
    except OffersError as exc:
        return _err(exc)


@require_http_methods(["PATCH"])
def offer_detail(request, offer_id):
    if (locked := _locked()):
        return locked
    o = service.get_offer(offer_id)
    if o is None:
        return _missing("offer")
    try:
        return JsonResponse({"ok": True, "offer": offer_dict(service.update_offer(_actor(request), o, _body(request), _ip(request)))})
    except OffersError as exc:
        return _err(exc)


@require_http_methods(["GET", "POST"])
def coupons(request):
    if (locked := _locked()):
        return locked
    if request.method == "GET":
        return JsonResponse({"coupons": [coupon_dict(c) for c in service.list_coupons()]})
    try:
        return JsonResponse({"ok": True, "coupon": coupon_dict(service.create_coupon(_actor(request), _body(request), _ip(request)))}, status=201)
    except OffersError as exc:
        return _err(exc)


@require_http_methods(["PATCH"])
def coupon_detail(request, coupon_id):
    if (locked := _locked()):
        return locked
    c = service.get_coupon(coupon_id)
    if c is None:
        return _missing("coupon")
    try:
        return JsonResponse({"ok": True, "coupon": coupon_dict(service.update_coupon(_actor(request), c, _body(request), _ip(request)))})
    except OffersError as exc:
        return _err(exc)


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "PATCH":
        if (locked := _locked()):
            return locked
        try:
            return JsonResponse({"ok": True, **service.update_settings(_actor(request), _body(request), _ip(request))})
        except OffersError as exc:
            return _err(exc)
    return JsonResponse({**service.get_settings(), "enabled": conf.feature_allowed()})


@require_POST
def preview(request):
    """What the billing screen shows before the bill is saved. Not locked: with the plan off it simply returns no discounts."""
    raw = _body(request).get("lines")
    lines = []
    for item in raw if isinstance(raw, list) else []:
        pid = item.get("product_id") if isinstance(item, dict) else None
        p = Product.objects.filter(pk=pid).first() if service.valid_id(pid) else None
        if p is None:
            continue
        try:
            qty = parse_qty(item.get("qty"), p.unit, catalog_conf.units(include_hidden=True))
        except Exception:
            continue
        lines.append({"product_id": str(p.pk), "category_id": str(p.category_id or ""), "qty_milli": qty, "price_paise": p.price_paise})
    res = service.evaluate(lines, str(_body(request).get("coupon") or ""))
    res["by_product"] = {l["product_id"]: d for l, d in zip(lines, res["line_discounts"]) if d}   # the screen keeps one line per product
    return JsonResponse(res)


@require_http_methods(["GET", "POST"])
def gifts(request):
    if (locked := _locked()):
        return locked
    if request.method == "GET":
        return JsonResponse({"gifts": [gift_dict(g) for g in service.list_gifts()]})
    try:
        return JsonResponse({"ok": True, "gift": gift_dict(service.create_gift(_actor(request), _body(request), _ip(request)))}, status=201)
    except OffersError as exc:
        return _err(exc)


@require_http_methods(["PATCH", "DELETE"])
def gift_detail(request, gift_id):
    if (locked := _locked()):
        return locked
    g = service.get_gift(gift_id)
    if g is None:
        return _missing("gift")
    if request.method == "DELETE":
        service.delete_gift(_actor(request), g, _ip(request))
        return JsonResponse({"ok": True})
    try:
        return JsonResponse({"ok": True, "gift": gift_dict(service.update_gift(_actor(request), g, _body(request), _ip(request)))})
    except OffersError as exc:
        return _err(exc)


@require_http_methods(["POST", "DELETE"])
def gift_image(request, gift_id):
    if (locked := _locked()):
        return locked
    g = service.get_gift(gift_id)
    if g is None:
        return _missing("gift")
    try:
        if request.method == "DELETE":
            g = service.remove_gift_image(_actor(request), g, _ip(request))
        else:
            g = service.set_gift_image(_actor(request), g, request.FILES.get("file"), _ip(request))
    except OffersError as exc:
        return _err(exc)
    return JsonResponse({"ok": True, "gift": gift_dict(g)})


@require_GET
def gift_image_file(request, gift_id, variant):
    g = service.get_gift(gift_id)
    path = service.gift_image_path(g, variant) if g else None
    if path is None:
        return _missing("picture")
    resp = FileResponse(open(path, "rb"), content_type="image/webp")
    resp["Cache-Control"] = "private, max-age=86400"     # the address carries ?v=, which changes with the picture
    return resp
