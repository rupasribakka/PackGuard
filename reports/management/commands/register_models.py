"""Register the three trained models and their evaluation from engine/artifacts/metrics.json."""
import json
import os
from datetime import date

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError

from core.models import MalwareFamily
from engine.classify import ARTIFACT_DIR
from reports.models import EvaluationRun, ModelVersion


class Command(BaseCommand):
    help = "Read engine/artifacts/metrics.json and create ModelVersion and EvaluationRun records."

    def handle(self, *args, **opts):
        path = os.path.join(ARTIFACT_DIR, "metrics.json")
        if not os.path.exists(path):
            raise CommandError(f"{path} not found. Run research/03_train_and_evaluate.py and copy its output first.")
        with open(path, encoding="utf-8") as fh:
            m = json.load(fh)
        run = m.get("run_name", f"run-{date.today():%Y%m%d}")
        for fam, n in m.get("family_counts", {}).items():
            obj, _ = MalwareFamily.objects.get_or_create(name=fam)
            obj.sample_count = n
            obj.save(update_fields=["sample_count"])
        for kind, block in m["models"].items():
            ModelVersion.objects.filter(kind=kind).update(is_active=False)
            allm = block["subsets"].get("all", {})
            mv = ModelVersion.objects.create(
                name=run, kind=kind, files_path=ARTIFACT_DIR, trained_on=date.today(),
                n_samples=m.get("n_samples", 0), n_families=len(m.get("families", [])),
                accuracy=allm.get("accuracy"), macro_precision=allm.get("macro_precision"),
                macro_recall=allm.get("macro_recall"), macro_f1=allm.get("macro_f1"), is_active=True,
                notes=m.get("protocol", ""))
            for subset, s in block["subsets"].items():
                ev = EvaluationRun(model_version=mv, subset=subset, protocol=m.get("protocol", ""),
                                   n_test=s.get("n", 0), accuracy=s.get("accuracy"),
                                   macro_precision=s.get("macro_precision"), macro_recall=s.get("macro_recall"),
                                   macro_f1=s.get("macro_f1"), metrics=s)
                img = block.get("confusion_matrix") if subset == "all" else None
                if img and os.path.exists(os.path.join(ARTIFACT_DIR, img)):
                    with open(os.path.join(ARTIFACT_DIR, img), "rb") as fh:
                        ev.confusion_matrix_image.save(f"{run}-{img}", File(fh), save=False)
                ev.save()
            self.stdout.write(f"Registered {mv}")
        self.stdout.write(self.style.SUCCESS("Done. Restart the server so the new artifacts load."))
