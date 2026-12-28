from django.urls import include, path

urlpatterns = [path("api/returns/", include("dsp_returns.django_app.urls")), path("api/sales/", include("dsp_sales.django_app.urls"))]
