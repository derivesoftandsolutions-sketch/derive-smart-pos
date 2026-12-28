from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/printing/. The host's route rules decide who may call (README).
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^devices/?$", views.devices),
    re_path(r"^test/?$", views.test_print),
    re_path(r"^drawer/?$", views.drawer),
    re_path(r"^slip/?$", views.print_slip),
    re_path(r"^cut-test/?$", views.cut_test),
    re_path(r"^setup-script/?$", views.setup_script),
    re_path(rf"^preview/(?P<invoice_id>{ID})/?$", views.preview),
    re_path(rf"^print/(?P<invoice_id>{ID})/?$", views.print_invoice),
]
