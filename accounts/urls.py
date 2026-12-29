from django.urls import path

from . import views

app_name = "accounts"
urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("verify/", views.verify, name="verify"),
    path("resend/<str:purpose>/", views.resend, name="resend"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("forgot/", views.forgot, name="forgot"),
    path("forgot/verify/", views.reset_verify, name="reset_verify"),
    path("reset/", views.reset, name="reset"),
    path("profile/", views.profile, name="profile"),
    path("password/", views.change_password, name="password"),
]
