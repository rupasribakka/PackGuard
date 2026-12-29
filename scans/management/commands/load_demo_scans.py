"""Analyse the harmless files in samples_demo/ into a user's history (for demos)."""
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
import hashlib

from scans.models import Analysis
from scans.services import run_analysis


class Command(BaseCommand):
    help = "Run the benign demo files in samples_demo/ through the pipeline for one account."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="analyst@packguard.local")

    def handle(self, *args, email, **opts):
        user = User.objects.filter(email=email).first()
        if not user:
            raise CommandError(f"No account {email}. Run create_demo_users first.")
        for f in sorted(Path(settings.BASE_DIR, "samples_demo").glob("*.exe")):
            # results saved before the IPM inspector existed have no inspector data: analyse them again
            sha = hashlib.sha256(f.read_bytes()).hexdigest()
            Analysis.objects.filter(sample__owner=user, sample__sha256=sha, ipm_cells=[]).delete()
            a, reused = run_analysis(user, SimpleUploadedFile(f.name, f.read_bytes()))
            state = "packed" if a.is_packed else "not packed"
            self.stdout.write(f"{f.name}: {state}, score {a.packing_score}{' (already there)' if reused else ''}")
