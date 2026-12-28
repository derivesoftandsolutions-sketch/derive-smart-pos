import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import service
from .service import ConsoleError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _wrap(fn):
    def inner(request, *a, **kw):
        try:
            return fn(request, *a, **kw)
        except ConsoleError as exc:
            return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)
    inner.__name__ = fn.__name__
    return inner


def _ctx(request):
    return getattr(request, "dsp_user", None), request.META.get("REMOTE_ADDR", "")


@require_GET
def mode(request):
    return JsonResponse({"console": True})


@_wrap
@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse(service.get_settings())
    actor, ip = _ctx(request)
    return JsonResponse(service.update_settings(actor, _body(request), ip))


@require_GET
def stats(request):
    return JsonResponse(service.stats())


@_wrap
@require_http_methods(["GET", "POST"])
def plans(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        service.create_plan(actor, _body(request), ip)
    return JsonResponse({"plans": service.list_plans()}, status=201 if request.method == "POST" else 200)


@_wrap
@require_http_methods(["PATCH"])
def plan(request, pk):
    actor, ip = _ctx(request)
    service.update_plan(actor, pk, _body(request), ip)
    return JsonResponse({"plans": service.list_plans()})


@_wrap
@require_http_methods(["GET", "POST"])
def shops(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        s = service.create_shop(actor, _body(request), ip)
        return JsonResponse({"shop": service.shop_dict(s, True)}, status=201)
    g = request.GET
    return JsonResponse({"shops": service.list_shops(g.get("q", ""), g.get("state", ""), g.get("archived") == "1")})


@_wrap
@require_http_methods(["GET", "PATCH"])
def shop(request, pk):
    if request.method == "PATCH":
        actor, ip = _ctx(request)
        service.update_shop(actor, pk, _body(request), ip)
    return JsonResponse({"shop": service.get_shop(pk)})


def _shop_action(fn):
    @_wrap
    @require_POST
    def view(request, pk, *extra):
        actor, ip = _ctx(request)
        fn(actor, pk, request, ip)
        return JsonResponse({"shop": service.get_shop(pk)})
    view.__name__ = fn.__name__
    return view


subscribe = _shop_action(lambda a, pk, r, ip: service.subscribe(a, pk, _body(r), ip))
payment = _shop_action(lambda a, pk, r, ip: service.record_payment(a, pk, _body(r), ip))
suspend = _shop_action(lambda a, pk, r, ip: service.set_suspended(a, pk, True, ip))
resume = _shop_action(lambda a, pk, r, ip: service.set_suspended(a, pk, False, ip))
unbind = _shop_action(lambda a, pk, r, ip: service.unbind(a, pk, ip))


@_wrap
@require_POST
def cancel_sub(request, pk, sub_id):
    actor, ip = _ctx(request)
    service.cancel_subscription(actor, pk, sub_id, ip)
    return JsonResponse({"shop": service.get_shop(pk)})


@_wrap
@require_GET
def suggest(request, pk):
    return JsonResponse(service.suggest(pk))


@_wrap
@require_http_methods(["GET", "POST"])
def notices(request):
    if request.method == "POST":
        actor, ip = _ctx(request)
        service.create_notice(actor, _body(request), ip)
    return JsonResponse({"notices": service.list_notices()}, status=201 if request.method == "POST" else 200)


@_wrap
@require_POST
def notice_end(request, pk):
    actor, ip = _ctx(request)
    service.end_notice(actor, pk, ip)
    return JsonResponse({"notices": service.list_notices()})


@_wrap
@require_POST
def sync(request):
    return JsonResponse({"ok": True, **service.sync(_body(request), request.META.get("REMOTE_ADDR", ""))})
