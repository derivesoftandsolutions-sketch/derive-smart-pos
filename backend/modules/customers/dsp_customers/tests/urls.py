from django.urls import include, path

urlpatterns = [path("api/customers/", include("dsp_customers.django_app.urls"))]
