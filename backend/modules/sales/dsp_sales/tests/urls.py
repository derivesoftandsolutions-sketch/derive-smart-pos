from django.urls import include, path

urlpatterns = [path("api/sales/", include("dsp_sales.django_app.urls"))]
