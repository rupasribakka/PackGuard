from django.urls import path

from . import views

app_name = "adminconsole"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("users/", views.users, name="users"),
    path("users/<int:pk>/toggle/", views.user_toggle, name="user_toggle"),
    path("users/<int:pk>/role/", views.user_role, name="user_role"),
    path("models/", views.models_view, name="models"),
    path("models/<int:pk>/activate/", views.model_activate, name="model_activate"),
    path("evaluations/", views.evaluations, name="evaluations"),
]
