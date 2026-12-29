import json
from collections import Counter

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import ActivityLog
from accounts.services import log
from core.models import MalwareFamily
from engine.packing import RULES
from engine.pipeline import STAGES

from .models import Analysis, SectionInfo
from .services import UploadError, run_analysis, section_map

TABS = [("verdict", "Verdict"), ("packing", "Packing"), ("sections", "Sections"), ("imports", "Imports"),
        ("ipm", "IPM inspector"), ("explanation", "Explanation"), ("compare", "Baseline vs proposed")]
SORTS = {"newest": "-created_at", "oldest": "created_at", "name": "sample__original_name",
         "score": "-packing_score", "size": "-sample__size_bytes"}


def _mine(request):
    return Analysis.objects.filter(sample__owner=request.user).select_related("sample", "predicted_family",
                                                                              "baseline_family")


def _wants_json(request):
    return request.headers.get("x-requested-with") == "fetch"


def score_histogram(scores, step=10):
    """Ten buckets 0-9 ... 90-100 with bar heights in percent of the tallest."""
    buckets = [0] * 10
    for s in scores:
        buckets[min(9, int(s) // step)] += 1
    peak = max(buckets) or 1
    return [{"lo": i * step, "hi": 100 if i == 9 else i * step + step - 1, "n": n,
             "pct": round(100 * n / peak), "packed": i * step >= 50} for i, n in enumerate(buckets)]


@login_required
def dashboard(request):
    qs = _mine(request).filter(status=Analysis.Status.DONE)
    total = qs.count()
    packed = qs.filter(is_packed=True).count()
    top = (qs.exclude(predicted_family=None).values("predicted_family__name", "predicted_family__slug")
           .annotate(n=Count("id")).order_by("-n")[:5])
    scores = list(qs.values_list("packing_score", flat=True))
    rules = Counter(r["code"] for reasons in qs.values_list("packing_reasons", flat=True) for r in reasons)
    week_ago = timezone.now() - timezone.timedelta(days=7)
    recent = qs.prefetch_related(Prefetch("sections", queryset=SectionInfo.objects.order_by("order")))[:6]
    return render(request, "scans/dashboard.html", {
        "total": total, "packed": packed, "unpacked": total - packed,
        "packed_pct": round(100 * packed / total) if total else 0,
        "this_week": qs.filter(created_at__gte=week_ago).count(),
        "families_seen": qs.exclude(predicted_family=None).values("predicted_family").distinct().count(),
        "recent": [(a, section_map(list(a.sections.all()))) for a in recent],
        "top_families": top, "histogram": score_histogram(scores),
        "rule_counts": [{"code": c, "label": RULES[c][0], "n": rules.get(c, 0),
                         "pct": round(100 * rules.get(c, 0) / max(1, max(rules.values(), default=1)))} for c in RULES],
        "activity": request.user.activity.all()[:8],
        "latest_packed": qs.filter(is_packed=True).first(),
        "first_name": (request.user.full_name or "").split(" ")[0],
    })


@login_required
def new(request):
    if request.method == "POST":
        upload = request.FILES.get("file")
        if not upload:
            if _wants_json(request):
                return JsonResponse({"ok": False, "error": "Choose a file first."}, status=400)
            messages.error(request, "Choose a file first.")
        else:
            try:
                analysis, reused = run_analysis(request.user, upload)
            except UploadError as exc:
                if _wants_json(request):
                    return JsonResponse({"ok": False, "name": upload.name, "error": str(exc)}, status=400)
                messages.error(request, str(exc))
            else:
                log(request, request.user, ActivityLog.Action.ANALYSE, analysis.sample.sha256)
                if _wants_json(request):
                    return JsonResponse({
                        "ok": True, "reused": reused, "url": analysis.get_absolute_url(),
                        "name": analysis.sample.original_name, "sha256": analysis.sample.sha256,
                        "packed": analysis.is_packed, "score": analysis.packing_score,
                        "family": analysis.predicted_family.name if analysis.predicted_family else None,
                        "confidence": analysis.confidence,
                        "ms": analysis.timings_ms.get("total"),
                    })
                if reused:
                    messages.info(request, "You analysed this exact file before (same SHA-256), so here is that result.")
                return redirect(analysis)
    return render(request, "scans/new.html", {"stages": STAGES})


def _entropy_bars(sections):
    """Bar heights for the per-section entropy chart (0 to 8 bits per byte)."""
    return [{"s": s, "pct": round(100 * s.entropy / 8, 1), "hot": s.high_entropy} for s in sections]


@login_required
def detail(request, pk):
    a = get_object_or_404(_mine(request), pk=pk)
    tab = request.GET.get("tab", "verdict")
    if tab not in dict(TABS):
        tab = "verdict"
    sections = list(a.sections.all())
    contributions = list(a.contributions.all()[:12])
    max_abs = max((abs(c.shap_value) for c in contributions), default=0) or 1
    for c in contributions:
        c.bar = round(100 * abs(c.shap_value) / max_abs, 1)
    imports = a.imports_summary or {}
    evidence = _evidence(a, sections, imports)
    others = _mine(request).exclude(pk=a.pk).order_by("-created_at")[:20]
    fired = {r["code"]: r for r in a.packing_reasons}
    all_rules = [{"code": c, "label": l, "weight": w, "fired": fired.get(c)} for c, (l, w) in RULES.items()]
    return render(request, "scans/detail.html", {
        "a": a, "tab": tab, "tabs": TABS, "sections": sections, "smap": section_map(sections),
        "entropy_bars": _entropy_bars(sections), "contributions": contributions, "evidence": evidence,
        "others": others, "all_rules": all_rules,
        "inspector": {"cells": a.ipm_cells, "hex": a.metadata_hex} if tab == "ipm" else None,
    })


def _evidence(a, sections, imports):
    """A short, ordered list of the facts an analyst reads first."""
    out = []
    if a.is_packed:
        out.append(("packed", f"Looks packed: score {a.packing_score} of 100 from {len(a.packing_reasons)} rule(s)."))
    else:
        out.append(("clean", f"Does not look packed: score {a.packing_score} of 100."))
    hot = [s.name or "(unnamed)" for s in sections if s.high_entropy]
    if hot:
        out.append(("packed", "High entropy in " + ", ".join(hot[:3]) + "."))
    sus = imports.get("suspicious", [])
    if sus:
        out.append(("threat", "Imports from " + ", ".join(g["group"].lower() for g in sus[:3]) + " API groups."))
    if a.header_summary.get("is_dotnet"):
        out.append(("info", ".NET assembly: the import table is expected to be tiny."))
    if not a.header_summary.get("timestamp_valid", True):
        out.append(("info", "Compile timestamp is zero or out of range."))
    if a.has_prediction and not a.models_agree:
        out.append(("info", "Baseline MCPDS and the proposed model disagree on the family."))
    return out


@login_required
def export_json(request, pk):
    a = get_object_or_404(_mine(request), pk=pk)
    data = {
        "file": {"name": a.sample.original_name, "sha256": a.sample.sha256, "size_bytes": a.sample.size_bytes},
        "analysed_at": a.created_at.isoformat(),
        "packing": {"is_packed": a.is_packed, "score": a.packing_score, "packer_hint": a.packer_hint,
                    "reasons": a.packing_reasons, "max_entropy": a.max_entropy},
        "header": a.header_summary,
        "sections": [{"name": s.name, "virtual_size": s.virtual_size, "raw_size": s.raw_size, "entropy": s.entropy,
                      "executable": s.is_exec, "writable": s.is_write, "entry_point": s.is_entry}
                     for s in a.sections.all()],
        "imports": a.imports_summary,
        "static_features": a.static_features,
        "prediction": {"family": a.predicted_family.name if a.predicted_family else None, "confidence": a.confidence,
                       "top3": a.top3, "baseline_family": a.baseline_family.name if a.baseline_family else None,
                       "baseline_confidence": a.baseline_confidence},
        "explanation": [{"feature": c.feature_name, "label": c.label, "value": c.feature_value, "shap": c.shap_value}
                        for c in a.contributions.all()],
        "timings_ms": a.timings_ms,
    }
    resp = HttpResponse(json.dumps(data, indent=2), content_type="application/json")
    resp["Content-Disposition"] = f'attachment; filename="packguard-{a.sample.sha256[:12]}.json"'
    return resp


@login_required
def compare(request):
    mine = _mine(request)
    ids = [x for x in (request.GET.get("a"), request.GET.get("b")) if x and x.isdigit()]
    pair = [get_object_or_404(mine, pk=int(i)) for i in ids[:2]]
    rows = []
    if len(pair) == 2:
        a, b = pair
        fa, fb = a.static_features or {}, b.static_features or {}
        from engine.static_features import FEATURE_LABELS, FEATURE_NAMES
        for name in FEATURE_NAMES:
            va, vb = fa.get(name), fb.get(name)
            if va is None or vb is None:
                continue
            rows.append({"label": FEATURE_LABELS[name], "a": va, "b": vb, "differs": abs(va - vb) > 1e-9})
        rows.sort(key=lambda r: not r["differs"])
    sides = [{"a": x, "smap": section_map(list(x.sections.all())),
              "bars": _entropy_bars(list(x.sections.all())),
              "codes": {r["code"] for r in x.packing_reasons}} for x in pair]
    return render(request, "scans/compare.html", {
        "sides": sides, "rows": rows, "choices": mine.order_by("-created_at")[:50],
        "a_id": ids[0] if ids else "", "b_id": ids[1] if len(ids) > 1 else "",
        "rules": [(c, l) for c, (l, _) in RULES.items()],
        "n_diff": sum(1 for r in rows if r["differs"]),
    })


@login_required
def print_view(request, pk):
    a = get_object_or_404(_mine(request), pk=pk)
    sections = list(a.sections.all())
    return render(request, "scans/print.html", {"a": a, "sections": sections, "smap": section_map(sections),
                                                "contributions": a.contributions.all()[:10]})


@login_required
def history(request):
    qs = _mine(request).prefetch_related(Prefetch("sections", queryset=SectionInfo.objects.order_by("order")))
    q = request.GET.get("q", "").strip()
    fam = request.GET.get("family", "")
    packed = request.GET.get("packed", "")
    sort = request.GET.get("sort", "newest")
    if q:
        qs = qs.filter(Q(sample__original_name__icontains=q) | Q(sample__sha256__istartswith=q.lower()))
    if fam:
        qs = qs.filter(predicted_family__slug=fam)
    if packed in {"yes", "no"}:
        qs = qs.filter(is_packed=(packed == "yes"))
    qs = qs.order_by(SORTS.get(sort, "-created_at"), "-id")
    page = Paginator(qs, 15).get_page(request.GET.get("page"))
    rows = [(a, section_map(list(a.sections.all()))) for a in page.object_list]
    params = request.GET.copy()
    params.pop("page", None)
    sort_params = request.GET.copy()
    sort_params.pop("sort", None)
    sort_params.pop("page", None)
    return render(request, "scans/history.html", {
        "page": page, "rows": rows, "q": q, "family": fam, "packed": packed, "sort": sort,
        "sorts": [("newest", "Newest"), ("oldest", "Oldest"), ("score", "Packing score"), ("name", "Name"), ("size", "Size")],
        "families": MalwareFamily.objects.all(), "querystring": params.urlencode(),
        "sort_qs": sort_params.urlencode(), "filtered": bool(q or fam or packed),
    })


@login_required
@require_POST
def delete(request, pk):
    a = get_object_or_404(_mine(request), pk=pk)
    name = a.sample.original_name
    sample = a.sample
    for f in (a.ipm_image, a.gradcam_image, a.shap_image):
        if f:
            f.delete(save=False)
    a.delete()
    if not sample.analyses.exists():
        sample.delete()
    log(request, request.user, ActivityLog.Action.DELETE, name)
    messages.success(request, f"Deleted the scan of {name}.")
    return redirect("scans:history")
