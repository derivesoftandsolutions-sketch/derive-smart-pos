from django.urls import include, path

urlpatterns = [path("api/printing/", include("dsp_printing.django_app.urls")), path("api/sales/", include("dsp_sales.django_app.urls"))]
