from functools import lru_cache

from .stories import CLUES, FAMILY_STORY, KINDS

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from engine.pipeline import STAGES

from .models import MalwareFamily


@lru_cache(maxsize=1)
def demo_specimen():
    """Analyse the bundled packed-looking demo file once and keep the facts the landing page shows.
    Real output of the pipeline; the file is harmless and cannot run."""
    from pathlib import Path

    from django.conf import settings

    from engine.packing import analyse_packing
    from engine.pe_parser import parse_pe

    path = Path(settings.BASE_DIR, "samples_demo", "launcher-64-packed-demo.exe")
    if not path.exists():
        return None
    parsed = parse_pe(str(path))
    pk = analyse_packing(parsed)
    secs = parsed["sections"]
    total = sum(max(s["raw_size"], 1) for s in secs) or 1
    smap = [{"name": s["name"], "entropy": s["entropy"], "raw": s["raw_size"],
             "pct": max(100 * max(s["raw_size"], 1) / total, 1.5), "shade": min(9, int(s["entropy"] * 10 / 8.0001)),
             "hot": s["raw_size"] >= 512 and s["entropy"] > 7.2} for s in secs]
    return {"name": path.name, "sha": parsed["sha256"], "size": parsed["size_bytes"], "score": pk["score"],
            "reasons": pk["reasons"], "hint": pk["packer_hint"], "smap": smap, "machine": parsed["header"]["machine"]}


def home(request):
    return render(request, "core/home.html", {"stages": STAGES, "families": MalwareFamily.objects.filter(is_active=True),
                                              "specimen": demo_specimen()})


@login_required
def help_page(request):
    from engine.packing import HIGH_ENTROPY, KNOWN_PACKER_SECTIONS, RULES
    return render(request, "core/help.html", {
        "rules": [(c, l, w) for c, (l, w) in RULES.items()], "stages": STAGES, "threshold": HIGH_ENTROPY,
        "packers": sorted(set(KNOWN_PACKER_SECTIONS.values())),
    })


def method(request):
    return render(request, "core/method.html", {"stages": STAGES, "clues": CLUES})


def _family_cards(qs):
    kinds = {k["key"]: k for k in KINDS}
    cards = []
    for f in qs:
        story = FAMILY_STORY.get(f.slug, {})
        kind = kinds.get(f.category, {"key": f.category, "name": f.get_category_display(), "art": "stealer", "tone": "ink"})
        cards.append({"f": f, "story": story, "kind": kind})
    return cards


def families_public(request):
    fams = MalwareFamily.objects.filter(is_active=True)
    cards = _family_cards(fams)
    kinds = [dict(k, members=[c["f"].name for c in cards if c["kind"]["key"] == k["key"]]) for k in KINDS]
    return render(request, "core/families.html", {"families": fams, "cards": cards, "kinds": kinds})


TEAM = [
    {"name": "B. Rupasri", "roll": "23BQ1A4701", "initials": "BR", "tone": "info"},
    {"name": "K. Sereena Josephine", "roll": "23BQ1A4750", "initials": "KS", "tone": "packed"},
    {"name": "I. Krishna Sri", "roll": "23BQ1A4727", "initials": "IK", "tone": "clean"},
    {"name": "K. Venkata Jhansi", "roll": "23BQ1A4732", "initials": "KJ", "tone": "threat"},
]
MILESTONES = [
    {"name": "Review 1", "what": "Problem, design and a working static demo", "state": "now"},
    {"name": "Review 2", "what": "Trained models and the three-way evaluation", "state": "next"},
    {"name": "Final review", "what": "Complete system, report and results", "state": "later"},
]
STACK = ["Python 3.12", "Django 5.2", "pefile", "NumPy", "TensorFlow", "scikit-learn", "SHAP", "SQLite"]


def about(request):
    return render(request, "core/about.html", {"team": TEAM, "milestones": MILESTONES, "stack": STACK})


@login_required
def families_app(request):
    fams = MalwareFamily.objects.filter(is_active=True).annotate(
        mine=Count("predicted_analyses", filter=Q(predicted_analyses__sample__owner=request.user)))
    return render(request, "core/families_app.html", {"families": fams, "cards": _family_cards(fams), "kinds": KINDS})


@login_required
def family_detail(request, slug):
    fam = get_object_or_404(MalwareFamily, slug=slug)
    analyses = fam.predicted_analyses.filter(sample__owner=request.user).select_related("sample")[:50]
    card = _family_cards([fam])[0]
    return render(request, "core/family_detail.html", {"family": fam, "analyses": analyses, "card": card})


@login_required
def notifications(request):
    items = list(request.user.notifications.all()[:100])
    response = render(request, "core/notifications.html", {"items": items})
    request.user.notifications.filter(is_read=False, pk__in=[n.pk for n in items]).update(is_read=True)
    return response


@login_required
@require_POST
def notifications_read_all(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect("core:notifications")


def error_403(request, exception=None):
    return render(request, "errors/error.html", {"code": 403, "title": "This page is not open to your account",
                                                 "text": "Ask an admin if you need access."}, status=403)


def error_404(request, exception=None):
    return render(request, "errors/error.html", {"code": 404, "title": "Nothing lives at this address",
                                                 "text": "The link may be old, or the scan was deleted."}, status=404)


def error_500(request):
    return render(request, "errors/error.html", {"code": 500, "title": "Something broke on our side",
                                                 "text": "Try again. If it keeps happening, tell the team what you did."}, status=500)
