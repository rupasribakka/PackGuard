from django.urls import path

from . import views

app_name = "scans"
urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("new/", views.new, name="new"),
    path("", views.history, name="history"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/print/", views.print_view, name="print"),
    path("<int:pk>/export.json", views.export_json, name="export"),
    path("compare/", views.compare, name="compare"),
    path("<int:pk>/delete/", views.delete, name="delete"),
]
