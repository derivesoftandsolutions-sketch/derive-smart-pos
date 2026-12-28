from django.http import JsonResponse
from django.urls import include, path


def ok(request):
    return JsonResponse({"ok": True, "user": getattr(request.dsp_user, "email", None)})


urlpatterns = [
    path("api/accounts/", include("dsp_accounts.django_app.urls")),
    path("api/demo/open/", ok),
    path("api/demo/anyone/", ok),
    path("api/demo/sell/", ok),
    path("api/demo/cancel/", ok),
    path("api/demo/settings/", ok),
    path("api/demo/unruled/", ok),   # deliberately has no route rule
]
