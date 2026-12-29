from django.conf import settings
from django.db import models
from django.utils.text import slugify


class MalwareFamily(models.Model):
    class Category(models.TextChoices):
        STEALER = "stealer", "Information stealer"
        RAT = "rat", "Remote access trojan"
        LOADER = "loader", "Loader / downloader"
        KEYLOGGER = "keylogger", "Keylogger"
        TROJAN = "trojan", "Trojan"
        OTHER = "other", "Other"

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True)
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.OTHER)
    description = models.TextField(blank=True)
    sample_count = models.PositiveIntegerField(default=0, help_text="Samples of this family in the training set")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "malware families"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=120)
    message = models.CharField(max_length=300)
    link = models.CharField(max_length=200, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
