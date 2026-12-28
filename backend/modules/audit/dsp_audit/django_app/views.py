from datetime import datetime

from django.http import JsonResponse
from django.views.decorators.http import require_GET

from . import service
from .models import AuditEntry


def _entry(e: AuditEntry) -> dict:
    return {"seq": e.seq, "at": e.at.isoformat(), "actor_id": e.actor_id, "actor_name": e.actor_name,
            "action": e.action, "target_type": e.target_type, "target_id": e.target_id, "detail": e.detail, "ip": e.ip}


@require_GET
def entries(request):
    """Newest first. ?action=auth.login  ?actor=<id>  ?since=<ISO time>  ?before=<seq>  ?limit=50"""
    qs = AuditEntry.objects.order_by("-seq")
    q = request.GET
    if q.get("action"):
        qs = qs.filter(action__startswith=q["action"])
    if q.get("actor"):
        qs = qs.filter(actor_id=q["actor"])
    try:
        if q.get("since"):
            qs = qs.filter(at__gte=datetime.fromisoformat(q["since"]))
        if q.get("before"):
            qs = qs.filter(seq__lt=int(q["before"]))
        limit = max(1, min(int(q.get("limit", 50)), service.page_max()))
    except ValueError:
        return JsonResponse({"error": "bad filter"}, status=400)
    return JsonResponse({"entries": [_entry(e) for e in qs[:limit]]})


@require_GET
def verify(request):
    result = service.verify_all()
    return JsonResponse({"ok": result.ok, "checked": result.checked, "bad_seq": result.bad_seq,
                         "reason": result.reason, "head_hash": result.head_hash})
