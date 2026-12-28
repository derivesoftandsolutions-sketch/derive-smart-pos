from django.urls import include, path

urlpatterns = [path("api/giftcards/", include("dsp_giftcards.django_app.urls")), path("api/sales/", include("dsp_sales.django_app.urls")),
               path("api/customers/", include("dsp_customers.django_app.urls")), path("api/returns/", include("dsp_returns.django_app.urls"))]
