from datetime import timedelta

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from accounts.models import User
from reports.models import EvaluationRun, ModelVersion
from scans.models import Analysis


@admin_required
def dashboard(request):
    since = timezone.now() - timedelta(days=13)
    per_day = {r["d"]: r["n"] for r in Analysis.objects.filter(created_at__gte=since)
               .annotate(d=TruncDate("created_at")).values("d").annotate(n=Count("id"))}
    days = [(timezone.localdate() - timedelta(days=i)) for i in range(13, -1, -1)]
    series = [{"day": d, "n": per_day.get(d, 0)} for d in days]
    peak = max([s["n"] for s in series] + [1])
    fams = (Analysis.objects.exclude(predicted_family=None).values("predicted_family__name")
            .annotate(n=Count("id")).order_by("-n")[:8])
    return render(request, "adminconsole/dashboard.html", {
        "users_total": User.objects.count(), "users_active": User.objects.filter(is_active=True).count(),
        "scans_total": Analysis.objects.count(), "packed_total": Analysis.objects.filter(is_packed=True).count(),
        "series": series, "peak": peak, "fams": fams, "fam_total": sum(f["n"] for f in fams) or 1,
        "active_model": ModelVersion.objects.filter(is_active=True, kind=ModelVersion.Kind.PROPOSED).first(),
    })


@admin_required
def users(request):
    qs = User.objects.annotate(n_scans=Count("samples")).order_by("-date_joined")
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(email__icontains=q) | qs.filter(full_name__icontains=q)
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(request, "adminconsole/users.html", {"page": page, "q": q, "roles": User.Role.choices})


@admin_required
@require_POST
def user_toggle(request, pk):
    u = get_object_or_404(User, pk=pk)
    if u == request.user:
        messages.error(request, "You cannot deactivate your own account.")
    else:
        u.is_active = not u.is_active
        u.save(update_fields=["is_active"])
        messages.success(request, f"{u.email} is now {'active' if u.is_active else 'deactivated'}.")
    return redirect("adminconsole:users")


@admin_required
@require_POST
def user_role(request, pk):
    u = get_object_or_404(User, pk=pk)
    role = request.POST.get("role")
    if u == request.user:
        messages.error(request, "You cannot change your own role.")
    elif role in dict(User.Role.choices):
        u.role = role
        u.save(update_fields=["role"])
        messages.success(request, f"{u.email} is now {u.get_role_display()}.")
    return redirect("adminconsole:users")


@admin_required
def models_view(request):
    return render(request, "adminconsole/models.html", {"models": ModelVersion.objects.all()})


@admin_required
@require_POST
def model_activate(request, pk):
    mv = get_object_or_404(ModelVersion, pk=pk)
    ModelVersion.objects.filter(kind=mv.kind).update(is_active=False)
    mv.is_active = True
    mv.save(update_fields=["is_active"])
    messages.success(request, f"{mv} is now the active {mv.get_kind_display()} record.")
    return redirect("adminconsole:models")


@admin_required
def evaluations(request):
    return render(request, "adminconsole/evaluations.html",
                  {"runs": EvaluationRun.objects.select_related("model_version")})
