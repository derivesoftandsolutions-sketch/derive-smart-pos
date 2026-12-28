from django.urls import include, path

urlpatterns = [path("api/loyalty/", include("dsp_loyalty.django_app.urls")), path("api/sales/", include("dsp_sales.django_app.urls")),
               path("api/customers/", include("dsp_customers.django_app.urls"))]
