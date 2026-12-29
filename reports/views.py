from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import EvaluationRun, ModelVersion

ORDER = {"baseline": 0, "static": 1, "proposed": 2}


def comparison_rows():
    """One row per model kind (latest version), with all / packed / unpacked metrics."""
    latest = {}
    for mv in ModelVersion.objects.all():
        latest.setdefault(mv.kind, mv)
    rows = []
    for kind, mv in sorted(latest.items(), key=lambda kv: ORDER.get(kv[0], 9)):
        ev = {e.subset: e for e in mv.evaluations.all()}
        rows.append({"mv": mv, "all": ev.get("all"), "packed": ev.get("packed"), "unpacked": ev.get("unpacked")})
    return rows


@login_required
def model_performance(request):
    rows = comparison_rows()
    matrices = EvaluationRun.objects.filter(subset="all").exclude(confusion_matrix_image="").select_related("model_version")
    return render(request, "reports/models.html", {"rows": rows, "matrices": matrices})
