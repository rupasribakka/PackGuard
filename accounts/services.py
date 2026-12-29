"""OTP, lockout and activity helpers."""
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone

from .models import ActivityLog, EmailOTP


def client_ip(request):
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    return (fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR")) or None


def log(request, user, action, detail=""):
    ActivityLog.objects.create(user=user, action=action, detail=detail[:255], ip=client_ip(request))


def issue_otp(user, purpose) -> str:
    EmailOTP.objects.filter(user=user, purpose=purpose, used=False).update(used=True)
    code = f"{secrets.randbelow(1_000_000):06d}"
    EmailOTP.objects.create(user=user, purpose=purpose, code_hash=make_password(code),
                            expires_at=timezone.now() + timedelta(minutes=settings.OTP_TTL_MINUTES))
    subject = "Your PackGuard verification code" if purpose == EmailOTP.Purpose.SIGNUP else "Your PackGuard password reset code"
    send_mail(subject,
              f"Hello {user.full_name or user.email},\n\nYour code is {code}. It expires in "
              f"{settings.OTP_TTL_MINUTES} minutes and works once.\n\nIf you did not ask for it, ignore this email.\n\nPackGuard",
              None, [user.email], fail_silently=False)
    return code


def latest_otp(user, purpose):
    return EmailOTP.objects.filter(user=user, purpose=purpose, used=False).first()


def verify_otp(user, purpose, code: str) -> tuple[bool, str]:
    otp = latest_otp(user, purpose)
    if otp is None or not otp.is_live:
        return False, "This code has expired. Ask for a new one."
    otp.attempts += 1
    if check_password(code.strip(), otp.code_hash):
        otp.used = True
        otp.save(update_fields=["attempts", "used"])
        return True, ""
    otp.save(update_fields=["attempts"])
    left = settings.OTP_MAX_ATTEMPTS - otp.attempts
    return False, (f"That code is not right. {left} attempt{'s' if left != 1 else ''} left."
                   if left > 0 else "Too many wrong codes. Ask for a new one.")


def resend_wait_seconds(user, purpose) -> int:
    otp = EmailOTP.objects.filter(user=user, purpose=purpose).first()
    if not otp:
        return 0
    elapsed = (timezone.now() - otp.created_at).total_seconds()
    return max(0, int(settings.OTP_RESEND_SECONDS - elapsed))


# ---- login lockout (per email, in cache)
def _key(email):
    return f"login-fails:{email.lower()}"


def is_locked(email) -> bool:
    return cache.get(_key(email), 0) >= settings.LOGIN_MAX_FAILS


def record_fail(email) -> int:
    k = _key(email)
    n = cache.get(k, 0) + 1
    cache.set(k, n, settings.LOGIN_LOCK_MINUTES * 60)
    return n


def clear_fails(email):
    cache.delete(_key(email))
