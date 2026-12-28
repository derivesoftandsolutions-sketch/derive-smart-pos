from django.urls import include, path

urlpatterns = [path("api/messages/", include("dsp_messages.django_app.urls"))]
