"""Upload validation and the bridge between Django and engine.pipeline."""
import hashlib
import os
import secrets
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.db import transaction

from core.models import MalwareFamily, Notification
from engine.pe_parser import InvalidPEError
from engine.pipeline import analyse
from reports.models import ModelVersion

from .models import Analysis, FeatureContribution, Sample, SectionInfo


class UploadError(ValueError):
    pass


def validate_upload(f) -> None:
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise UploadError("Upload a Windows executable (.exe, .dll or .sys).")
    if f.size == 0:
        raise UploadError("That file is empty.")
    if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise UploadError(f"That file is over {settings.MAX_UPLOAD_MB} MB.")
    head = f.read(2)
    f.seek(0)
    if head != b"MZ":
        raise UploadError("That is not a Windows PE file (it does not start with MZ).")


def save_to_quarantine(f) -> tuple[Path, str]:
    """Write the upload under a random name with no extension and hash it on the way."""
    qdir = Path(settings.QUARANTINE_DIR)
    qdir.mkdir(parents=True, exist_ok=True)
    path = qdir / secrets.token_hex(16)
    h = hashlib.sha256()
    with open(path, "wb") as out:
        for chunk in f.chunks():
            h.update(chunk)
            out.write(chunk)
    return path, h.hexdigest()


def _family(name):
    if not name:
        return None
    fam, _ = MalwareFamily.objects.get_or_create(name=name)
    return fam


def run_analysis(user, upload) -> tuple[Analysis, bool]:
    """Returns (analysis, reused). Raises UploadError for bad files."""
    validate_upload(upload)
    path, sha = save_to_quarantine(upload)
    try:
        existing = Analysis.objects.filter(sample__owner=user, sample__sha256=sha, status=Analysis.Status.DONE).first()
        if existing:
            return existing, True

        workdir = Path(tempfile.mkdtemp(prefix="packguard-"))
        try:
            try:
                result = analyse(str(path), out_dir=str(workdir))
            except InvalidPEError as exc:
                raise UploadError(str(exc)) from exc
            with transaction.atomic():
                sample, _ = Sample.objects.update_or_create(
                    owner=user, sha256=sha,
                    defaults={"original_name": os.path.basename(upload.name)[:255], "size_bytes": upload.size,
                              "raw_deleted": settings.DELETE_RAW_AFTER_ANALYSIS})
                analysis = _store(sample, result, workdir)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
    finally:
        if settings.DELETE_RAW_AFTER_ANALYSIS:
            path.unlink(missing_ok=True)

    fam = analysis.predicted_family.name if analysis.predicted_family else "no model yet"
    Notification.objects.create(user=user, title="Analysis finished",
                                message=f"{upload.name}: {fam}, {'packed' if analysis.is_packed else 'not packed'}.",
                                link=analysis.get_absolute_url())
    return analysis, False


def _store(sample, r, workdir: Path) -> Analysis:
    pred = r["prediction"] or {}
    exp = r["explanation"] or {}
    pk = r["packing"]
    a = Analysis.objects.create(
        sample=sample,
        model_version=ModelVersion.objects.filter(kind=ModelVersion.Kind.PROPOSED, is_active=True).first(),
        is_packed=pk["is_packed"], packing_score=pk["score"], packing_reasons=pk["reasons"],
        packer_hint=pk["packer_hint"], max_entropy=pk["max_entropy"], metadata_len=r["metadata_len"],
        metadata_hex=r.get("metadata_hex", ""), ipm_cells=r.get("ipm_cells", []),
        header_summary=r["header"], imports_summary=r["imports"], static_features=r["static_features"],
        predicted_family=_family(pred.get("family")), confidence=pred.get("confidence"), top3=pred.get("top3", []),
        baseline_family=_family(pred.get("baseline_family")), baseline_confidence=pred.get("baseline_confidence"),
        baseline_top3=pred.get("baseline_top3", []), xai_method=exp.get("method", ""),
        gradcam_pairs=exp.get("gradcam_pairs", []), timings_ms=r["timings_ms"],
    )
    for key, field in (("ipm", "ipm_image"), ("gradcam", "gradcam_image"), ("shap", "shap_image")):
        src = r["images"].get(key)
        if src and os.path.exists(src):
            with open(src, "rb") as fh:
                getattr(a, field).save(f"{a.pk}/{key}.png", File(fh), save=False)
    a.save()
    SectionInfo.objects.bulk_create([
        SectionInfo(analysis=a, order=s["index"], name=s["name"][:16], virtual_size=s["virtual_size"],
                    raw_size=s["raw_size"], entropy=s["entropy"], is_exec=s["is_exec"], is_write=s["is_write"],
                    is_entry=s["is_entry"]) for s in r["sections"]])
    FeatureContribution.objects.bulk_create([
        FeatureContribution(analysis=a, feature_name=c["feature"], label=c["label"], feature_value=c["value"],
                            shap_value=c["contribution"], rank=c["rank"]) for c in exp.get("contributions", [])[:20]])
    return a


def section_map(sections) -> list[dict]:
    """Widths (percent of raw size) for the section map strip; empty sections get a sliver."""
    total = sum(max(s.raw_size, 1) for s in sections) or 1
    return [{"s": s, "pct": max(100 * max(s.raw_size, 1) / total, 1.5),
             "shade": min(9, int(s.entropy * 10 / 8.0001))} for s in sections]
