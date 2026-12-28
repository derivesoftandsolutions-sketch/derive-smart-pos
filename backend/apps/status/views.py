from django.conf import settings
from django.db import connection
from django.http import JsonResponse


def health(request):
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            db_ok = cur.fetchone()[0] == 1
    except Exception:
        db_ok = False
    return JsonResponse({
        "status": "ok" if db_ok else "degraded", "app": "derive-pos-backend", "version": settings.APP_VERSION, "db_ok": db_ok,
        "auth_enforced": bool(settings.ACCOUNTS_ENFORCE), "developer_mode": bool(settings.ACCOUNTS_DEVELOPER_MODE),
    })
