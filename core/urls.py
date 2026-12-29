from django.urls import path

from . import views

app_name = "core"
urlpatterns = [
    path("", views.home, name="home"),
    path("method/", views.method, name="method"),
    path("families/", views.families_public, name="families"),
    path("about/", views.about, name="about"),
    path("app/families/", views.families_app, name="families_app"),
    path("app/families/<slug:slug>/", views.family_detail, name="family_detail"),
    path("help/", views.help_page, name="help"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read-all/", views.notifications_read_all, name="notifications_read_all"),
]
