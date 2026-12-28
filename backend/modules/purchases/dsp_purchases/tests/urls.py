from django.urls import include, path

urlpatterns = [path("api/purchases/", include("dsp_purchases.django_app.urls"))]
