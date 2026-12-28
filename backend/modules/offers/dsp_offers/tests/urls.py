from django.urls import include, path

urlpatterns = [path("api/offers/", include("dsp_offers.django_app.urls")), path("api/sales/", include("dsp_sales.django_app.urls"))]
