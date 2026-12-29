from django.db import models


class ModelVersion(models.Model):
    class Kind(models.TextChoices):
        BASELINE = "baseline", "Baseline MCPDS"
        PROPOSED = "proposed", "Proposed (fusion)"
        STATIC = "static", "Static features only"

    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    files_path = models.CharField(max_length=255, blank=True)
    trained_on = models.DateField(null=True, blank=True)
    n_samples = models.PositiveIntegerField(default=0)
    n_families = models.PositiveIntegerField(default=0)
    accuracy = models.FloatField(null=True, blank=True)
    macro_precision = models.FloatField(null=True, blank=True)
    macro_recall = models.FloatField(null=True, blank=True)
    macro_f1 = models.FloatField(null=True, blank=True)
    is_active = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.get_kind_display()})"


class EvaluationRun(models.Model):
    class Subset(models.TextChoices):
        ALL = "all", "All files"
        PACKED = "packed", "Packed files"
        UNPACKED = "unpacked", "Unpacked files"

    model_version = models.ForeignKey(ModelVersion, on_delete=models.CASCADE, related_name="evaluations")
    subset = models.CharField(max_length=10, choices=Subset.choices, default=Subset.ALL)
    protocol = models.CharField(max_length=40, default="hold-out 80/20")
    n_test = models.PositiveIntegerField(default=0)
    accuracy = models.FloatField(null=True, blank=True)
    macro_precision = models.FloatField(null=True, blank=True)
    macro_recall = models.FloatField(null=True, blank=True)
    macro_f1 = models.FloatField(null=True, blank=True)
    metrics = models.JSONField(default=dict)
    confusion_matrix_image = models.ImageField(upload_to="evaluations/", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["model_version", "subset"]
