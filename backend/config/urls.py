from django.conf import settings
from django.urls import include, path

urlpatterns = [
    path("api/accounts/", include("dsp_accounts.django_app.urls")),
    path("api/catalog/", include("dsp_catalog.django_app.urls")),
    path("api/customers/", include("dsp_customers.django_app.urls")),
    path("api/counters/", include("dsp_counters.django_app.urls")),
    path("api/messages/", include("dsp_messages.django_app.urls")),
    path("api/messaging/", include("dsp_messaging.django_app.urls")),
    path("api/offers/", include("dsp_offers.django_app.urls")),
    path("api/purchases/", include("dsp_purchases.django_app.urls")),
    path("api/expenses/", include("dsp_expenses.django_app.urls")),
    path("api/reports/", include("dsp_reports.django_app.urls")),
    path("api/printing/", include("dsp_printing.django_app.urls")),
    path("api/sales/", include("dsp_sales.django_app.urls")),
    path("api/returns/", include("dsp_returns.django_app.urls")),
    path("api/shifts/", include("dsp_shifts.django_app.urls")),
    path("api/loyalty/", include("dsp_loyalty.django_app.urls")),
    path("api/meetings/", include("dsp_meetings.django_app.urls")),
    path("api/licence/", include("dsp_licence.django_app.urls")),
    path("api/giftcards/", include("dsp_giftcards.django_app.urls")),
    path("api/oilmill/", include("dsp_oilmill.django_app.urls")),
    path("api/gst/", include("dsp_gst.django_app.urls")),
    path("api/scales/", include("dsp_scales.django_app.urls")),
    path("api/store/", include("dsp_store.django_app.urls")),
    path("api/masters/", include("dsp_masters.django_app.urls")),
    path("api/audit/", include("dsp_audit.django_app.urls")),
    path("api/", include("apps.status.urls")),
]
if getattr(settings, "CONTROL_MODE", False):      # the developer's own server only
    urlpatterns.insert(0, path("api/console/", include("dsp_console.django_app.urls")))
