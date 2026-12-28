from django.urls import include, path

urlpatterns = [path("api/reports/", include("dsp_reports.django_app.urls")), path("api/sales/", include("dsp_sales.django_app.urls"))]


def counter_one(request):
    return ("c1", "Counter 1")


def deny(key):
    return False
