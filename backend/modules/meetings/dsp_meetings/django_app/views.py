import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import service
from .service import MeetingError


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _fail(exc: MeetingError):
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


def _ctx(request):
    return request.dsp_user, request.META.get("REMOTE_ADDR", "")


def _int(request, name: str) -> int:
    try:
        return max(0, int(request.GET.get(name, "0") or 0))
    except ValueError:
        return 0


def _wrap(fn):
    def inner(request, *a, **kw):
        try:
            return fn(request, *a, **kw)
        except MeetingError as exc:
            return _fail(exc)
    inner.__name__ = fn.__name__
    return inner


@_wrap
@require_http_methods(["GET"])
def settings_view(request):
    return JsonResponse(service.get_settings())


@_wrap
@require_http_methods(["PATCH"])
def host_settings(request):
    actor, ip = _ctx(request)
    return JsonResponse(service.update_settings(actor, _body(request), ip))


@_wrap
@require_GET
def host_people(request):
    return JsonResponse({"people": service.people()})


@_wrap
@require_http_methods(["GET", "POST"])
def host_meetings(request):
    actor, ip = _ctx(request)
    if request.method == "POST":
        m = service.create_meeting(actor, _body(request), ip)
        return JsonResponse({"meeting": service.meeting_dict(m, with_codes=True)}, status=201)
    return JsonResponse({"meetings": service.list_for(actor)})


@_wrap
@require_GET
def host_meeting(request, pk):
    return JsonResponse({"meeting": service.get_meeting(pk)})


@_wrap
@require_POST
def host_end(request, pk):
    actor, ip = _ctx(request)
    return JsonResponse({"meeting": service.meeting_dict(service.end_meeting(actor, pk, ip), with_codes=True)})


@_wrap
@require_POST
def host_invite(request, pk):
    actor, ip = _ctx(request)
    inv = service.add_person(actor, pk, _body(request), ip)
    return JsonResponse({"invite": service.invite_dict(inv, True)}, status=201)


@_wrap
@require_POST
def host_revoke(request, pk, invite_id):
    actor, ip = _ctx(request)
    return JsonResponse({"invite": service.invite_dict(service.revoke(actor, pk, invite_id, ip), False)})


@_wrap
@require_GET
def mine(request):
    return JsonResponse({"invitations": service.mine(request.dsp_user)})


@_wrap
@require_POST
def join(request):
    return JsonResponse(service.join_with_code(request.dsp_user, str(_body(request).get("code", ""))))


@_wrap
@require_POST
def enter(request, pk):
    return JsonResponse(service.enter(request.dsp_user, pk))


@_wrap
@require_GET
def poll(request, pk):
    return JsonResponse(service.poll(request.dsp_user, pk, _int(request, "signal"), _int(request, "chat")))


@_wrap
@require_POST
def signal(request, pk):
    service.signal(request.dsp_user, pk, _body(request))
    return JsonResponse({"ok": True})


@_wrap
@require_POST
def chat(request, pk):
    c = service.say(request.dsp_user, pk, str(_body(request).get("text", "")))
    return JsonResponse({"ok": True, "id": c.id}, status=201)
