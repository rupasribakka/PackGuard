from django.conf import settings
from django.db import models
from django.urls import reverse


class Sample(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="samples")
    original_name = models.CharField(max_length=255)
    sha256 = models.CharField(max_length=64, db_index=True)
    size_bytes = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)
    raw_deleted = models.BooleanField(default=False)

    class Meta:
        ordering = ["-uploaded_at"]
        constraints = [models.UniqueConstraint(fields=["owner", "sha256"], name="unique_sample_per_owner")]

    @property
    def short_hash(self) -> str:
        return f"{self.sha256[:12]}…{self.sha256[-6:]}"

    def __str__(self):
        return self.original_name


class Analysis(models.Model):
    class Status(models.TextChoices):
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    sample = models.ForeignKey(Sample, on_delete=models.CASCADE, related_name="analyses")
    model_version = models.ForeignKey("reports.ModelVersion", on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DONE)
    error_message = models.TextField(blank=True)

    is_packed = models.BooleanField(default=False)
    packing_score = models.PositiveSmallIntegerField(default=0)
    packing_reasons = models.JSONField(default=list)
    packer_hint = models.CharField(max_length=40, blank=True)
    max_entropy = models.FloatField(default=0)
    metadata_len = models.PositiveIntegerField(default=0)
    metadata_hex = models.TextField(blank=True, help_text="PE header + section table bytes (hex), for the IPM inspector")
    ipm_cells = models.JSONField(default=list, help_text="Non-zero IPM cells as [row, col, value]")
    header_summary = models.JSONField(default=dict)
    imports_summary = models.JSONField(default=dict)
    static_features = models.JSONField(default=dict)

    predicted_family = models.ForeignKey("core.MalwareFamily", on_delete=models.SET_NULL, null=True, blank=True,
                                         related_name="predicted_analyses")
    confidence = models.FloatField(null=True, blank=True)
    top3 = models.JSONField(default=list)
    baseline_family = models.ForeignKey("core.MalwareFamily", on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name="baseline_analyses")
    baseline_confidence = models.FloatField(null=True, blank=True)
    baseline_top3 = models.JSONField(default=list)
    xai_method = models.CharField(max_length=60, blank=True)
    gradcam_pairs = models.JSONField(default=list)

    ipm_image = models.ImageField(upload_to="analyses/", blank=True)
    gradcam_image = models.ImageField(upload_to="analyses/", blank=True)
    shap_image = models.ImageField(upload_to="analyses/", blank=True)
    timings_ms = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "analyses"

    def get_absolute_url(self):
        return reverse("scans:detail", args=[self.pk])

    @property
    def has_prediction(self) -> bool:
        return self.predicted_family_id is not None

    @property
    def models_agree(self) -> bool:
        return self.predicted_family_id == self.baseline_family_id


class SectionInfo(models.Model):
    analysis = models.ForeignKey(Analysis, on_delete=models.CASCADE, related_name="sections")
    order = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=16)
    virtual_size = models.PositiveBigIntegerField()
    raw_size = models.PositiveBigIntegerField()
    entropy = models.FloatField()
    is_exec = models.BooleanField(default=False)
    is_write = models.BooleanField(default=False)
    is_entry = models.BooleanField(default=False)

    class Meta:
        ordering = ["order"]

    @property
    def high_entropy(self) -> bool:
        return self.raw_size >= 512 and self.entropy > 7.2


class FeatureContribution(models.Model):
    analysis = models.ForeignKey(Analysis, on_delete=models.CASCADE, related_name="contributions")
    feature_name = models.CharField(max_length=60)
    label = models.CharField(max_length=80)
    feature_value = models.FloatField(null=True, blank=True)
    shap_value = models.FloatField()
    rank = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["rank"]
