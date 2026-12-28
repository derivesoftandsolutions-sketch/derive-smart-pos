from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/counters/. The host's route rules decide who may call (README).
urlpatterns = [
    re_path(r"^$", views.counters),
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^claim/?$", views.claim),
    re_path(r"^device/?$", views.device),
    re_path(r"^heartbeat/?$", views.heartbeat),
    re_path(r"^sign-off/?$", views.sign_off),
    re_path(rf"^(?P<counter_id>{ID})/link/?$", views.counter_link),
    re_path(rf"^(?P<counter_id>{ID})/unpair/?$", views.counter_unpair),
    re_path(rf"^(?P<counter_id>{ID})/?$", views.counter_detail),
]
