from django.contrib import admin

from .models import EvaluationRun, ModelVersion

admin.site.register(ModelVersion)
admin.site.register(EvaluationRun)
