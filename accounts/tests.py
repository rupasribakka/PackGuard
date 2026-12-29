import re

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import User


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SignupOTPTests(TestCase):
    pw = "Specimen#2026"

    def _signup(self, email="analyst@example.com"):
        return self.client.post(reverse("accounts:signup"), {"full_name": "Test Analyst", "email": email,
                                                              "password1": self.pw, "password2": self.pw})

    def _code(self):
        return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)

    def test_signup_sends_code_and_user_is_inactive(self):
        r = self._signup()
        self.assertRedirects(r, reverse("accounts:verify"))
        self.assertFalse(User.objects.get(email="analyst@example.com").is_active)
        self.assertEqual(len(mail.outbox), 1)

    def test_correct_code_activates_then_login_works(self):
        self._signup()
        r = self.client.post(reverse("accounts:verify"), {"code": self._code()})
        self.assertRedirects(r, reverse("accounts:login"))
        self.assertTrue(User.objects.get(email="analyst@example.com").is_active)
        r = self.client.post(reverse("accounts:login"), {"email": "analyst@example.com", "password": self.pw})
        self.assertRedirects(r, reverse("scans:dashboard"))

    def test_wrong_code_five_times_voids_it(self):
        self._signup()
        good = self._code()
        bad = "000000" if good != "000000" else "111111"
        for _ in range(5):
            self.client.post(reverse("accounts:verify"), {"code": bad})
        self.client.post(reverse("accounts:verify"), {"code": good})
        self.assertFalse(User.objects.get(email="analyst@example.com").is_active)

    def test_weak_password_rejected(self):
        r = self.client.post(reverse("accounts:signup"), {"full_name": "A", "email": "a@example.com",
                                                          "password1": "password", "password2": "password"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email="a@example.com").exists())


class LockoutTests(TestCase):
    def test_five_failures_lock_the_account(self):
        User.objects.create_user(email="x@example.com", password="Right#Pass1", full_name="X", is_active=True)
        for _ in range(5):
            self.client.post(reverse("accounts:login"), {"email": "x@example.com", "password": "wrong"})
        r = self.client.post(reverse("accounts:login"), {"email": "x@example.com", "password": "Right#Pass1"})
        self.assertContains(r, "Too many failed attempts")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ResetTests(TestCase):
    def test_reset_flow(self):
        User.objects.create_user(email="r@example.com", password="Old#Pass123", full_name="R", is_active=True)
        self.client.post(reverse("accounts:forgot"), {"email": "r@example.com"})
        code = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        self.assertRedirects(self.client.post(reverse("accounts:reset_verify"), {"code": code}), reverse("accounts:reset"))
        self.client.post(reverse("accounts:reset"), {"password1": "New#Pass456", "password2": "New#Pass456"})
        self.assertTrue(User.objects.get(email="r@example.com").check_password("New#Pass456"))

    def test_unknown_email_gives_same_answer(self):
        r = self.client.post(reverse("accounts:forgot"), {"email": "nobody@example.com"})
        self.assertRedirects(r, reverse("accounts:reset_verify"))
        self.assertEqual(len(mail.outbox), 0)
