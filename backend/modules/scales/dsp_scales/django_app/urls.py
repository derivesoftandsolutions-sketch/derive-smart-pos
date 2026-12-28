from django.urls import re_path

from . import views

# mount at api/scales/. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^helper-token/?$", views.helper_token_view),
    re_path(r"^live/?$", views.live_view),
    re_path(r"^helper-config/?$", views.helper_config_view),
]
