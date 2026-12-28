from django.urls import include, path

urlpatterns = [path("api/expenses/", include("dsp_expenses.django_app.urls"))]
