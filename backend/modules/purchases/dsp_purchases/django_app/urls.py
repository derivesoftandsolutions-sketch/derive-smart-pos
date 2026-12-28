from django.urls import re_path

from . import views

ID = r"[0-9a-fA-F-]{36}"

# mount at api/purchases/. The host's route rules decide who may call (purchases.manage for all of it).
urlpatterns = [
    re_path(r"^$", views.purchases),
    re_path(r"^production/?$", views.production),
    re_path(r"^suppliers/?$", views.suppliers),
    re_path(rf"^suppliers/(?P<supplier_id>{ID})/?$", views.supplier_detail),
    re_path(rf"^suppliers/(?P<supplier_id>{ID})/payment/?$", views.supplier_payment),
    re_path(rf"^suppliers/(?P<supplier_id>{ID})/adjust/?$", views.supplier_adjust),
    re_path(rf"^(?P<purchase_id>{ID})/cancel/?$", views.cancel),
    re_path(rf"^(?P<purchase_id>{ID})/?$", views.purchase_detail),
]
