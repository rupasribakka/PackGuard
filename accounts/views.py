from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.models import Notification

from . import services
from .forms import ChangePasswordForm, EmailForm, LoginForm, OTPForm, ProfileForm, SetPasswordForm, SignupForm
from .models import ActivityLog, EmailOTP, User

PENDING_KEY = "pending_user_id"
RESET_KEY = "reset_user_id"
RESET_OK_KEY = "reset_verified"


def _home_for(user):
    return reverse("adminconsole:dashboard") if user.is_admin_role else reverse("scans:dashboard")


def signup(request):
    if request.user.is_authenticated:
        return redirect(_home_for(request.user))
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        user = User.objects.filter(email=d["email"]).first()
        if user is None:
            user = User.objects.create_user(email=d["email"], password=d["password1"], full_name=d["full_name"],
                                            is_active=False)
        else:  # an unverified earlier attempt: refresh it
            user.full_name = d["full_name"]
            user.set_password(d["password1"])
            user.save()
        services.issue_otp(user, EmailOTP.Purpose.SIGNUP)
        services.log(request, user, ActivityLog.Action.SIGNUP)
        request.session[PENDING_KEY] = user.pk
        messages.info(request, f"We sent a 6-digit code to {user.email}.")
        return redirect("accounts:verify")
    return render(request, "accounts/signup.html", {"form": form})


def verify(request):
    user = User.objects.filter(pk=request.session.get(PENDING_KEY)).first()
    if user is None:
        return redirect("accounts:signup")
    form = OTPForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        ok, error = services.verify_otp(user, EmailOTP.Purpose.SIGNUP, form.cleaned_data["code"])
        if ok:
            user.is_active = True
            user.save(update_fields=["is_active"])
            request.session.pop(PENDING_KEY, None)
            Notification.objects.create(user=user, title="Welcome to PackGuard",
                                        message="Your email is verified. Upload a PE file to run your first analysis.",
                                        link=reverse("scans:new"))
            messages.success(request, "Email verified. You can log in now.")
            return redirect("accounts:login")
        form.add_error("code", error)
    return render(request, "accounts/verify.html", {
        "form": form, "email": user.email, "purpose": "signup",
        "wait": services.resend_wait_seconds(user, EmailOTP.Purpose.SIGNUP),
        "resend_url": reverse("accounts:resend", args=["signup"]),
    })


@require_POST
def resend(request, purpose):
    key = PENDING_KEY if purpose == "signup" else RESET_KEY
    user = User.objects.filter(pk=request.session.get(key)).first()
    if user is None:
        return redirect("accounts:signup" if purpose == "signup" else "accounts:forgot")
    otp_purpose = EmailOTP.Purpose.SIGNUP if purpose == "signup" else EmailOTP.Purpose.RESET
    wait = services.resend_wait_seconds(user, otp_purpose)
    if wait:
        messages.warning(request, f"Please wait {wait} seconds before asking for another code.")
    else:
        services.issue_otp(user, otp_purpose)
        messages.info(request, f"A new code is on its way to {user.email}.")
    return redirect("accounts:verify" if purpose == "signup" else "accounts:reset_verify")


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_home_for(request.user))
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        if services.is_locked(email):
            form.add_error(None, f"Too many failed attempts. Try again in {settings.LOGIN_LOCK_MINUTES} minutes.")
        else:
            pending = User.objects.filter(email=email, is_active=False).first()
            if pending and pending.check_password(form.cleaned_data["password"]):
                request.session[PENDING_KEY] = pending.pk
                if not services.resend_wait_seconds(pending, EmailOTP.Purpose.SIGNUP):
                    services.issue_otp(pending, EmailOTP.Purpose.SIGNUP)
                messages.info(request, "Verify your email first. We sent you a code.")
                return redirect("accounts:verify")
            user = authenticate(request, email=email, password=form.cleaned_data["password"])
            if user is None:
                n = services.record_fail(email)
                services.log(request, User.objects.filter(email=email).first(), ActivityLog.Action.LOGIN_FAILED)
                left = settings.LOGIN_MAX_FAILS - n
                form.add_error(None, "Email or password is not right." + (f" {left} attempts left." if 0 < left <= 3 else ""))
            else:
                services.clear_fails(email)
                login(request, user)
                if not form.cleaned_data["remember"]:
                    request.session.set_expiry(0)
                services.log(request, user, ActivityLog.Action.LOGIN)
                nxt = request.GET.get("next", "")
                return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else _home_for(user))
    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        services.log(request, request.user, ActivityLog.Action.LOGOUT)
    logout(request)
    messages.success(request, "You are logged out.")
    return redirect("core:home")


def forgot(request):
    form = EmailForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = User.objects.filter(email=form.cleaned_data["email"].lower(), is_active=True).first()
        if user:
            if not services.resend_wait_seconds(user, EmailOTP.Purpose.RESET):
                services.issue_otp(user, EmailOTP.Purpose.RESET)
            request.session[RESET_KEY] = user.pk
            request.session.pop(RESET_OK_KEY, None)
        # Same answer either way, so the form does not reveal which emails exist.
        messages.info(request, "If that email has an account, a reset code is on its way.")
        return redirect("accounts:reset_verify")
    return render(request, "accounts/forgot.html", {"form": form})


def reset_verify(request):
    user = User.objects.filter(pk=request.session.get(RESET_KEY)).first()
    form = OTPForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if user is None:
            form.add_error("code", "This code is not right.")
        else:
            ok, error = services.verify_otp(user, EmailOTP.Purpose.RESET, form.cleaned_data["code"])
            if ok:
                request.session[RESET_OK_KEY] = True
                return redirect("accounts:reset")
            form.add_error("code", error)
    return render(request, "accounts/verify.html", {
        "form": form, "email": user.email if user else "your inbox", "purpose": "reset",
        "wait": services.resend_wait_seconds(user, EmailOTP.Purpose.RESET) if user else 0,
        "resend_url": reverse("accounts:resend", args=["reset"]),
    })


def reset(request):
    user = User.objects.filter(pk=request.session.get(RESET_KEY)).first()
    if user is None or not request.session.get(RESET_OK_KEY):
        return redirect("accounts:forgot")
    form = SetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user.set_password(form.cleaned_data["password1"])
        user.save()
        services.clear_fails(user.email)
        services.log(request, user, ActivityLog.Action.PASSWORD, "reset with OTP")
        for k in (RESET_KEY, RESET_OK_KEY):
            request.session.pop(k, None)
        messages.success(request, "Password changed. Log in with the new one.")
        return redirect("accounts:login")
    return render(request, "accounts/reset.html", {"form": form})


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("accounts:profile")
    recent = request.user.activity.all()[:8]
    return render(request, "accounts/profile.html", {"form": form, "recent": recent})


@login_required
def change_password(request):
    form = ChangePasswordForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        request.user.set_password(form.cleaned_data["password1"])
        request.user.save()
        update_session_auth_hash(request, request.user)
        services.log(request, request.user, ActivityLog.Action.PASSWORD)
        Notification.objects.create(user=request.user, title="Password changed",
                                    message="Your password was changed. If this was not you, reset it now.")
        messages.success(request, "Password changed.")
        return redirect("accounts:profile")
    return render(request, "accounts/change_password.html", {"form": form})
