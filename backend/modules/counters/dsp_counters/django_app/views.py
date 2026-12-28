import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import conf, service
from .service import CountersError, counter_dict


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


def _err(exc: CountersError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _locked() -> JsonResponse | None:
    if conf.feature_allowed("counters"):
        return None
    return JsonResponse({"ok": False, "code": "FEATURE_LOCKED", "message": "Billing counters are not included in your plan."}, status=403)


def _secret(request) -> str:
    return request.COOKIES.get(conf.device_cookie(), "")


def _missing() -> JsonResponse:
    return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "That counter does not exist."}, status=404)


@require_http_methods(["GET", "POST"])
def counters(request):
    if (locked := _locked()):
        return locked
    if request.method == "GET":
        return JsonResponse({"counters": service.list_counters(), "settings": service.get_settings(), "addresses": service.network_addresses()})
    try:
        c, raw = service.create_counter(_actor(request), _body(request), _ip(request))
    except CountersError as exc:
        return _err(exc)
    return JsonResponse({"ok": True, "counter": counter_dict(c), "token": raw}, status=201)


@require_http_methods(["PATCH", "DELETE"])
def counter_detail(request, counter_id):
    if (locked := _locked()):
        return locked
    c = service.get_counter(counter_id)
    if c is None:
        return _missing()
    if request.method == "DELETE":
        service.delete_counter(_actor(request), c, _ip(request))
        return JsonResponse({"ok": True})
    try:
        return JsonResponse({"ok": True, "counter": counter_dict(service.update_counter(_actor(request), c, _body(request), _ip(request)))})
    except CountersError as exc:
        return _err(exc)


@require_http_methods(["GET", "POST"])
def counter_link(request, counter_id):
    """POST makes a new link. GET gives back the link that was made and not used yet, so its QR can be shown again."""
    if (locked := _locked()):
        return locked
    c = service.get_counter(counter_id)
    if c is None:
        return _missing()
    if request.method == "GET":
        token = service.open_link(c)
        return JsonResponse({"ok": True, "counter": counter_dict(c), "token": token}) if token else _err(CountersError("NO_OPEN_LINK", "There is no unused link. Make a new link.", 404))
    if not c.is_active:
        return _err(CountersError("COUNTER_OFF", "Switch the counter on first."))
    try:
        raw = service.new_link(_actor(request), c, str(_body(request).get("base", "")), _ip(request))
    except CountersError as exc:
        return _err(exc)
    return JsonResponse({"ok": True, "counter": counter_dict(c), "token": raw})


@require_POST
def counter_unpair(request, counter_id):
    if (locked := _locked()):
        return locked
    c = service.get_counter(counter_id)
    if c is None:
        return _missing()
    return JsonResponse({"ok": True, "counter": counter_dict(service.unpair(_actor(request), c, _ip(request)))})


@require_http_methods(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return JsonResponse({"settings": service.get_settings()})
    try:
        return JsonResponse({"ok": True, "settings": service.update_settings(_actor(request), _body(request), _ip(request))})
    except CountersError as exc:
        return _err(exc)


# ---- the device side
@require_POST
def claim(request):
    """Public. The device opens its link: it is paired and keeps a secret cookie. Nobody is signed in by this."""
    token = _body(request).get("token", "")
    try:
        c, raw = service.claim(token, _secret(request), request.META.get("HTTP_USER_AGENT", ""), _ip(request))
    except CountersError as exc:
        return _err(exc)
    resp = JsonResponse({"ok": True, "counter": {"number": c.number, "name": c.name, "daily": c.daily}})
    resp.set_cookie(conf.device_cookie(), raw, max_age=60 * 60 * 24 * 365 * 5, httponly=True, samesite="Lax", secure=conf.cookie_secure(), path="/")
    return resp


@require_GET
def device(request):
    """Public. Is this device a paired counter? The sign-in page shows the counter's name, or says why not."""
    c, why = service.device_counter(_secret(request))
    if c is not None:
        service.device_seen(_secret(request))
    s = service.get_settings()
    return JsonResponse({"counter": {"number": c.number, "name": c.name, "daily": c.daily} if c else None, "why": why, "require_link": s["require_link"]})


@require_POST
def heartbeat(request):
    user = _actor(request)
    c = service.heartbeat(user, _secret(request)) if user is not None else None
    return JsonResponse({"ok": True, "counter": {"number": c.number, "name": c.name} if c else None})


@require_POST
def sign_off(request):
    user = _actor(request)
    if user is not None:
        service.sign_off(user, _secret(request))
    return JsonResponse({"ok": True})
