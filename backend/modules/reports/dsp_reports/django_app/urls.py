from django.urls import re_path

from . import views

# mount at api/reports/. The host's route rules decide who may call (reports.view).
urlpatterns = [
    re_path(r"^ledger/?$", views.ledger),
    re_path(r"^ledger\.csv/?$", views.ledger_csv),
    re_path(r"^day-end/?$", views.day_end),
    re_path(r"^day-end\.csv/?$", views.day_end_csv),
    re_path(r"^stock/?$", views.stock),
    re_path(r"^stock\.csv/?$", views.stock_csv),
    re_path(r"^reorder/?$", views.reorder),
    re_path(r"^reorder\.csv/?$", views.reorder_csv),
    re_path(r"^purchases/?$", views.purchases),
    re_path(r"^purchases\.csv/?$", views.purchases_csv),
    re_path(r"^expenses/?$", views.expenses),
    re_path(r"^expenses\.csv/?$", views.expenses_csv),
]
