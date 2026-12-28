import json

from django.http import FileResponse, JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from . import service
from .service import MessagesError


def _err(exc: MessagesError) -> JsonResponse:
    return JsonResponse({"ok": False, "code": exc.code, "message": exc.message}, status=exc.status)


@require_GET
def conversations(request):
    return JsonResponse({"conversations": service.conversations(request.dsp_user), "unread": service.unread_total(request.dsp_user)})


@require_GET
def unread(request):
    return JsonResponse({"unread": service.unread_total(request.dsp_user)})


@require_http_methods(["GET", "POST"])
def thread(request, other_id):
    """GET: the chat (and mark theirs as read). POST (form data: body, file): send."""
    try:
        if request.method == "GET":
            return JsonResponse(service.thread(request.dsp_user, other_id))
        m = service.send(request.dsp_user, other_id, request.POST.get("body", ""), request.FILES.get("file"))
        return JsonResponse({"ok": True, "message": service.message_dict(m, request.dsp_user)}, status=201)
    except MessagesError as exc:
        return _err(exc)


@require_GET
def image(request, message_id):
    path = service.image_path(request.dsp_user, message_id, request.GET.get("size") == "thumb")
    if path is None:
        return JsonResponse({"ok": False, "code": "NOT_FOUND", "message": "No such picture."}, status=404)
    resp = FileResponse(open(path, "rb"), content_type="image/webp")
    resp["Cache-Control"] = "private, max-age=86400"
    return resp
