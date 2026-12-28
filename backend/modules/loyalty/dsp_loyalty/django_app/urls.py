from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/loyalty/. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(rf"^customers/(?P<customer_id>{ID})/?$", views.account),
    re_path(rf"^customers/(?P<customer_id>{ID})/adjust/?$", views.adjust),
]
