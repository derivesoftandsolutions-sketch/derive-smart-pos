from django.urls import re_path

from . import views

# mount at api/store/. The host's route rules decide who may call: reads need pos.use, writes settings.manage.
urlpatterns = [
    re_path(r"^states/?$", views.states),
    re_path(r"^pos-options/?$", views.pos_options),
    re_path(r"^$", views.profile),
]
