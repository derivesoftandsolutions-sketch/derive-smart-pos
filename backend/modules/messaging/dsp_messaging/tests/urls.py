from django.urls import include, path

urlpatterns = [path("api/messaging/", include("dsp_messaging.django_app.urls"))]
