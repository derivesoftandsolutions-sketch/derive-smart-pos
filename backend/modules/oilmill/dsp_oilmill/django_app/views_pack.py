from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from . import service, service_pack as sp
from .service import OilError
from .views import _body, _ctx, _fail

_NF = lambda what: JsonResponse({"ok": False, "code": "NOT_FOUND", "message": f"No such {what}."}, status=404)  # noqa: E731


def _view(methods):
    def deco(fn):
        def run(request, *a, **k):
            try:
                return fn(request, *a, **k)
            except OilError as exc:
                return _fail(exc)
        run.__name__ = fn.__name__
        return require_http_methods(methods)(run)
    return deco


@_view(["GET", "POST"])
def materials(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        return JsonResponse({"material": sp.material_dict(sp.create_material(actor, _body(request), ip))}, status=201)
    service.require_on()
    g = request.GET
    return JsonResponse({"items": sp.list_materials(q=g.get("q", ""), low=g.get("low") == "1", hidden=g.get("hidden") == "1")})


@_view(["PATCH"])
def material(request, pk):
    m = sp.get_material(pk)
    if m is None:
        return _NF("material")
    actor, ip = _ctx(request)
    return JsonResponse({"material": sp.material_dict(sp.update_material(actor, m, _body(request), ip))})


def _stock_view(fn_name):
    @_view(["POST"])
    def run(request, pk):
        m = sp.get_material(pk)
        if m is None:
            return _NF("material")
        actor, ip = _ctx(request)
        return JsonResponse({"material": sp.material_dict(getattr(sp, fn_name)(actor, m, _body(request), ip))})
    return run


material_receive, material_adjust = _stock_view("receive_material"), _stock_view("adjust_material")


@_view(["GET"])
def material_moves(request, pk):
    service.require_on()
    m = sp.get_material(pk)
    return _NF("material") if m is None else JsonResponse({"items": sp.material_moves(m)})


@_view(["GET"])
def alerts(request):
    service.require_on()
    return JsonResponse({"items": sp.list_materials(low=True)})


@_view(["GET", "POST"])
def variants(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        return JsonResponse({"variant": sp.variant_dict(sp.create_variant(actor, _body(request), ip))}, status=201)
    service.require_on()
    return JsonResponse({"items": sp.list_variants(hidden=request.GET.get("hidden") == "1")})


@_view(["PATCH"])
def variant(request, pk):
    v = sp.get_variant(pk)
    if v is None:
        return _NF("pack size")
    actor, ip = _ctx(request)
    return JsonResponse({"variant": sp.variant_dict(sp.update_variant(actor, v, _body(request), ip))})


@_view(["GET", "POST"])
def fills(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        return JsonResponse({"fill": sp.fill_dict(sp.create_fill(actor, _body(request), ip))}, status=201)
    service.require_on()
    try:
        return JsonResponse(sp.list_fills(limit=min(200, max(1, int(request.GET.get("limit", "50")))), offset=max(0, int(request.GET.get("offset", "0")))))
    except ValueError:
        raise OilError("BAD_PAGE", "Bad page numbers.") from None


@_view(["POST"])
def fill_cancel(request, pk):
    f = sp.get_fill(pk)
    if f is None:
        return _NF("filling")
    actor, ip = _ctx(request)
    return JsonResponse({"fill": sp.fill_dict(sp.cancel_fill(actor, f, ip))})
