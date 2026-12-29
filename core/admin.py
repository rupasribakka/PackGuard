from django.contrib import admin

from .models import MalwareFamily, Notification


@admin.register(MalwareFamily)
class MalwareFamilyAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "sample_count", "is_active"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["user", "title", "is_read", "created_at"]
