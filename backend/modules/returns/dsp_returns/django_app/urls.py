from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/returns/. The host's route rules decide who may call: lookup and reading need pos.use, making a return bills.cancel, settings settings.manage.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^lookup/?$", views.lookup),
    re_path(r"^returns/?$", views.returns),
    re_path(rf"^returns/(?P<return_id>{ID})/?$", views.return_detail),
]
