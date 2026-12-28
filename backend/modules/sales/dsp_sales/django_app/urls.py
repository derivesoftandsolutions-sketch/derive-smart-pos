from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/sales/. The host's route rules decide who may call: bills need pos.use, cancelling bills.cancel, settings settings.manage.
urlpatterns = [
    re_path(r"^settings/?$", views.settings_view),
    re_path(r"^summary/?$", views.summary_view),
    re_path(r"^invoices/?$", views.invoices),
    re_path(rf"^invoices/(?P<invoice_id>{ID})/?$", views.invoice_detail),
    re_path(rf"^cancel/(?P<invoice_id>{ID})/?$", views.invoice_cancel),
]
