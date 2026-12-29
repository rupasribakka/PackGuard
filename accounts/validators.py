import re

from django.core.exceptions import ValidationError


class CharacterMixValidator:
    """At least one letter, one digit and one symbol."""

    def validate(self, password, user=None):
        if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password) and re.search(r"[^A-Za-z0-9]", password)):
            raise ValidationError("Use at least one letter, one number and one symbol.", code="password_mix")

    def get_help_text(self):
        return "Use at least one letter, one number and one symbol."
