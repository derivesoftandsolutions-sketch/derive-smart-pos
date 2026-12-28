from django.urls import re_path

from . import views

# mount at api/giftcards/. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^lookup/?$", views.lookup_view),
    re_path(r"^cards/?$", views.cards_view),
    re_path(r"^cards/(?P<pk>[0-9a-fA-F-]+)/void/?$", views.void_view),
    re_path(r"^cards/(?P<pk>[0-9a-fA-F-]+)/adjust/?$", views.adjust_view),
    re_path(r"^cards/(?P<pk>[0-9a-fA-F-]+)/extend/?$", views.extend_view),
    re_path(r"^cards/(?P<pk>[0-9a-fA-F-]+)/?$", views.card_view),
]
