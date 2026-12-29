from django.urls import path

from . import views

app_name = "reports"
urlpatterns = [path("models/", views.model_performance, name="models")]
