from django.urls import re_path

from . import views

# mount at api/licence/. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^status/?$", views.status),
    re_path(r"^activate/?$", views.activate),
    re_path(r"^sync/?$", views.sync),
    re_path(r"^tick/?$", views.tick),
    re_path(r"^notices/?$", views.notices),
    re_path(r"^notices/(?P<pk>[0-9]+)/read/?$", views.read),
]
