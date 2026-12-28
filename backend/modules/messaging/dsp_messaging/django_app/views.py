import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import channels, contacts, reminders, sending, support
from .errors import MessagingError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "")


def _err(exc: MessagingError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message, "fields": exc.fields}, status=exc.status)


def guarded(view):
    def inner(request, *a, **kw):
        try:
            return view(request, *a, **kw)
        except MessagingError as exc:
            return _err(exc)
    inner.__name__ = view.__name__
    return inner


@require_GET
def summary(request):
    """For the billing screen: which channels can send right now."""
    return JsonResponse(channels.summary())


@require_GET
@guarded
def overview(request):
    return JsonResponse({**channels.status_all(), "contact": support.contact_options()})


@require_http_methods(["PUT", "POST", "DELETE"])
@guarded
def channel(request, name):
    if request.method == "DELETE":
        return JsonResponse(channels.disconnect(request.dsp_user, name, _ip(request)))
    return JsonResponse(channels.save(request.dsp_user, name, _body(request), _ip(request)))


@require_POST
@guarded
def check(request, name):
    return JsonResponse(channels.check(request.dsp_user, name))


@require_POST
@guarded
def pause(request, name):
    return JsonResponse(channels.pause(request.dsp_user, name, bool(_body(request).get("paused", True)), _ip(request)))


@require_POST
@guarded
def poll(request):
    return JsonResponse({**contacts.poll_telegram(request.dsp_user), "telegram": channels.channel_dict("telegram")})


@require_http_methods(["GET", "POST"])
@guarded
def contact_list(request):
    if request.method == "GET":
        return JsonResponse({"contacts": contacts.list_contacts(request.GET.get("q", ""))})
    d = _body(request)
    return JsonResponse(contacts.set_optin(request.dsp_user, str(d.get("phone", "")), str(d.get("name", "")),
                                           d.get("whatsapp") if isinstance(d.get("whatsapp"), bool) else None,
                                           d.get("telegram") if isinstance(d.get("telegram"), bool) else None, _ip(request)))


@require_POST
@guarded
def link_code(request):
    d = _body(request)
    return JsonResponse(contacts.customer_link_code(request.dsp_user, str(d.get("phone", "")), str(d.get("name", ""))))


@require_POST
@guarded
def send_invoice(request):
    d = _body(request)
    return JsonResponse(sending.send_invoice(request.dsp_user, str(d.get("invoice_id", "")), str(d.get("channel", "")), str(d.get("to", "")), _ip(request)))


@require_POST
@guarded
def send_offer(request):
    d = _body(request)
    chans = d.get("channels") if isinstance(d.get("channels"), list) else []
    return JsonResponse(sending.send_offer(request.dsp_user, str(d.get("text", "")), [str(c) for c in chans], _ip(request)))


@require_GET
def log(request):
    return JsonResponse({"log": support.recent_log()})


@require_http_methods(["GET", "POST"])
@guarded
def tickets(request):
    if request.method == "GET":
        return JsonResponse({"tickets": support.list_tickets(), "diagnostics": support.diagnostics(), "contact": support.contact_options()})
    d = _body(request)
    return JsonResponse(support.create_ticket(request.dsp_user, "setup" if d.get("kind") == "setup" else "help", d, _ip(request)), status=201)


@require_GET
@guarded
def dues(request):
    channels.need_feature()
    return JsonResponse({"dues": reminders.list_dues()})


@require_POST
@guarded
def send_reminders(request):
    d = _body(request)
    chans = d.get("channels") if isinstance(d.get("channels"), list) else []
    phones = [str(p) for p in d["phones"]] if isinstance(d.get("phones"), list) else None
    return JsonResponse(reminders.send_reminders(request.dsp_user, [str(c) for c in chans], phones, _ip(request)))
