from django.urls import include, path

urlpatterns = [path("api/store/", include("dsp_store.django_app.urls"))]
