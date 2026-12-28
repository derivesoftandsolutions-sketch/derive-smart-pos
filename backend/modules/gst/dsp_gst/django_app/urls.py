from django.urls import re_path

from . import views

# mount at api/gst/. The host's route rules decide who may call.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^report/?$", views.report_view),
    re_path(r"^export/?$", views.export_view),
    re_path(r"^ca/config/?$", views.ca_config_view),
    re_path(r"^ca/send/?$", views.ca_send_view),
    re_path(r"^ca/mark-sent/?$", views.ca_mark_view),
    re_path(r"^ca/zip/?$", views.ca_zip_view),
    re_path(r"^ca/?$", views.ca_status_view),
]
