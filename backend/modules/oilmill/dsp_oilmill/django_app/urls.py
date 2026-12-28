from django.urls import re_path

from . import views

# mount at api/oilmill/. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^batches/?$", views.batches_view),
    re_path(r"^batches/(?P<pk>[0-9a-fA-F-]+)/cancel/?$", views.cancel_view),
    re_path(r"^batches/(?P<pk>[0-9a-fA-F-]+)/?$", views.batch_view),
]
