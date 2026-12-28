from django.urls import re_path

from . import views

KIND = r"(?P<kind>brands|units|taxes|currencies)"
ID = r"[0-9a-fA-F-]{36}"

# mount at api/masters/. The host's route rules decide who may call (README): reads need masters.view; brands and units are
# written with masters.edit; tax rates and currencies with masters.settings.
urlpatterns = [
    re_path(rf"^{KIND}/?$", views.collection),
    re_path(rf"^{KIND}/(?P<item_id>{ID})/?$", views.item),
]
