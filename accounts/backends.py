from django.contrib.auth.backends import ModelBackend

from .models import User


class EmailBackend(ModelBackend):
    """Log in with email + password (case-insensitive email)."""

    def authenticate(self, request, email=None, password=None, username=None, **kwargs):
        email = (email or username or "").lower()
        user = User.objects.filter(email=email).first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
