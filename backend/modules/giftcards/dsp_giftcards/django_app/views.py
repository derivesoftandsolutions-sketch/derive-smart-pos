import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from . import service
from .service import GiftError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _fail(exc: GiftError):
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _ctx(request):
    return getattr(request, "dsp_user", None), request.META.get("REMOTE_ADDR", "")


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    try:
        if request.method == "GET":
            return JsonResponse(service.get_settings())
        actor, ip = _ctx(request)
        return JsonResponse(service.update_settings(actor, _body(request), ip))
    except GiftError as exc:
        return _fail(exc)


@require_http_methods(["GET", "POST"])
def cards_view(request):
    try:
        actor, ip = _ctx(request)
        if request.method == "POST":
            return JsonResponse({"card": service.card_dict(service.issue(actor, _body(request), ip))}, status=201)
        g = request.GET
        return JsonResponse(service.list_cards(q=g.get("q", ""), state=g.get("state", ""), limit=min(200, max(1, int(g.get("limit", "50") or 50))), offset=max(0, int(g.get("offset", "0") or 0))))
    except (GiftError, ValueError) as exc:
        return _fail(exc) if isinstance(exc, GiftError) else JsonResponse({"ok": False, "code": "BAD_PAGE", "message": "Bad page numbers."}, status=400)


@require_http_methods(["GET"])
def lookup_view(request):
    try:
        return JsonResponse({"card": service.lookup(request.GET.get("code", ""))})
    except GiftError as exc:
        return _fail(exc)


@require_http_methods(["GET"])
def card_view(request, pk):
    c = service.get_card(pk)
    if c is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That gift card does not exist."}, status=404)
    return JsonResponse({"card": service.card_dict(c), "entries": [service.entry_dict(e) for e in service.statement(c)]})


def _act(fn):
    @require_http_methods(["POST"])
    def view(request, pk):
        c = service.get_card(pk)
        if c is None:
            return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That gift card does not exist."}, status=404)
        try:
            actor, ip = _ctx(request)
            c = fn(actor, c, _body(request), ip)
        except GiftError as exc:
            return _fail(exc)
        return JsonResponse({"card": service.card_dict(c), "entries": [service.entry_dict(e) for e in service.statement(c)]})
    return view


void_view = _act(service.void)
adjust_view = _act(service.adjust)
extend_view = _act(lambda actor, c, body, ip: service.extend(actor, c, body.get("expires_on"), ip))
