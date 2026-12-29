from django.contrib import admin

from .models import Analysis, Sample


@admin.register(Sample)
class SampleAdmin(admin.ModelAdmin):
    list_display = ["original_name", "owner", "sha256", "size_bytes", "uploaded_at"]
    search_fields = ["original_name", "sha256"]


@admin.register(Analysis)
class AnalysisAdmin(admin.ModelAdmin):
    list_display = ["sample", "predicted_family", "confidence", "is_packed", "packing_score", "created_at"]
    list_filter = ["is_packed", "predicted_family"]
