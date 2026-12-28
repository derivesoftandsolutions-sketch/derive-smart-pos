from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/shifts/. The host's route rules: everything pos.use, settings settings.manage. Seeing other people's shifts needs reports.view.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^current/?$", views.current),
    re_path(r"^open/?$", views.open_),
    re_path(r"^move/?$", views.move),
    re_path(r"^close/?$", views.close),
    re_path(r"^shifts/?$", views.shifts),
    re_path(rf"^shifts/(?P<shift_id>{ID})/?$", views.shift_detail),
]
