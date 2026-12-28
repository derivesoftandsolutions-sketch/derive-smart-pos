from django.urls import re_path

from . import views

# mount at api/audit/ (before any catch-all route). The host guards both routes (permission audit.view).
urlpatterns = [
    re_path(r"^entries/?$", views.entries),
    re_path(r"^verify/?$", views.verify),
]
