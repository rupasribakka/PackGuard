import shutil
import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User

from .models import Analysis

DEMO = Path(__file__).resolve().parents[1] / "samples_demo"
TMP = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TMP + "/media", QUARANTINE_DIR=TMP + "/q")
class ScanFlowTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Pass#1234", full_name="A", is_active=True)
        self.other = User.objects.create_user(email="b@example.com", password="Pass#1234", full_name="B", is_active=True)
        self.client.force_login(self.user)

    def upload(self, name="launcher-64-packed-demo.exe"):
        data = (DEMO / name).read_bytes()
        return self.client.post(reverse("scans:new"), {"file": SimpleUploadedFile(name, data)})

    def test_upload_creates_analysis_and_deletes_raw(self):
        r = self.upload()
        a = Analysis.objects.get()
        self.assertRedirects(r, a.get_absolute_url())
        self.assertTrue(a.is_packed)
        self.assertEqual(a.sections.count(), 6)
        self.assertEqual(list(Path(TMP, "q").iterdir()), [])

    def test_every_tab_renders(self):
        self.upload()
        a = Analysis.objects.get()
        for tab in ("verdict", "packing", "sections", "imports", "ipm", "explanation", "compare"):
            self.assertEqual(self.client.get(a.get_absolute_url() + f"?tab={tab}").status_code, 200, tab)
        self.assertEqual(self.client.get(reverse("scans:print", args=[a.pk])).status_code, 200)

    def test_same_file_twice_reuses_result(self):
        self.upload()
        self.upload()
        self.assertEqual(Analysis.objects.count(), 1)

    def test_rejects_non_pe(self):
        r = self.client.post(reverse("scans:new"), {"file": SimpleUploadedFile("x.exe", b"hello" * 50)}, follow=True)
        self.assertContains(r, "not a Windows PE file")
        self.assertEqual(Analysis.objects.count(), 0)

    def test_other_user_cannot_open_scan(self):
        self.upload()
        a = Analysis.objects.get()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(a.get_absolute_url()).status_code, 404)

    def test_history_filter_and_delete(self):
        self.upload()
        self.upload("launcher-64.exe")
        r = self.client.get(reverse("scans:history") + "?packed=yes")
        self.assertContains(r, "launcher-64-packed-demo.exe")
        self.assertNotContains(r, ">launcher-64.exe<")
        a = Analysis.objects.get(is_packed=True)
        self.client.post(reverse("scans:delete", args=[a.pk]))
        self.assertEqual(Analysis.objects.count(), 1)

    def test_fetch_upload_returns_json(self):
        data = (DEMO / "launcher-64-packed-demo.exe").read_bytes()
        r = self.client.post(reverse("scans:new"), {"file": SimpleUploadedFile("x.exe", data)}, HTTP_X_REQUESTED_WITH="fetch")
        j = r.json()
        self.assertTrue(j["ok"]); self.assertTrue(j["packed"]); self.assertEqual(j["score"], 100)
        bad = self.client.post(reverse("scans:new"), {"file": SimpleUploadedFile("x.exe", b"MZnotreally")}, HTTP_X_REQUESTED_WITH="fetch")
        self.assertEqual(bad.status_code, 400); self.assertFalse(bad.json()["ok"])

    def test_ipm_inspector_data_and_export(self):
        self.upload()
        a = Analysis.objects.get()
        self.assertTrue(a.ipm_cells); self.assertTrue(a.metadata_hex.startswith("50450000"))
        r = self.client.get(a.get_absolute_url() + "?tab=ipm")
        self.assertContains(r, 'id="ipm-data"')
        r = self.client.get(reverse("scans:export", args=[a.pk]))
        self.assertEqual(r["Content-Type"], "application/json")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertEqual(r.json()["packing"]["score"], 100)

    def test_compare_two_scans(self):
        self.upload(); self.upload("launcher-64.exe")
        a, b = Analysis.objects.order_by("pk")
        r = self.client.get(reverse("scans:compare") + f"?a={a.pk}&b={b.pk}")
        self.assertContains(r, "Static features")
        self.assertGreater(r.context["n_diff"], 0)
        self.client.force_login(self.other)
        r = self.client.get(reverse("scans:compare") + f"?a={a.pk}&b={b.pk}")
        self.assertEqual(r.status_code, 404)

    def test_history_sort_and_help(self):
        self.upload(); self.upload("launcher-64.exe")
        for s in ("newest", "oldest", "name", "score", "size"):
            self.assertEqual(self.client.get(reverse("scans:history") + f"?sort={s}").status_code, 200)
        r = self.client.get(reverse("scans:history") + "?sort=score")
        self.assertEqual(r.context["rows"][0][0].packing_score, 100)
        self.assertContains(self.client.get(reverse("core:help")), "The six packing rules")

    def test_analyst_cannot_open_admin_console(self):
        self.assertEqual(self.client.get(reverse("adminconsole:dashboard")).status_code, 403)

    def test_all_app_pages_render(self):
        self.upload()
        for name in ("scans:dashboard", "scans:new", "scans:history", "core:families_app", "reports:models",
                     "core:notifications", "accounts:profile", "accounts:password"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


class PublicPagesTests(TestCase):
    def test_public_pages(self):
        for name in ("core:home", "core:method", "core:families", "core:about", "accounts:login",
                     "accounts:signup", "accounts:forgot"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_explainer_content(self):
        from django.core.management import call_command
        call_command("load_families", verbosity=0)
        r = self.client.get(reverse("core:method"))
        self.assertContains(r, "Six clues that give a wrapper away")
        self.assertEqual(sum(c["weight"] for c in r.context["clues"]), 110)
        r = self.client.get(reverse("core:families"))
        self.assertEqual(len(r.context["cards"]), 8)
        self.assertTrue(all(c["story"].get("plain") for c in r.context["cards"]))
        self.assertContains(r, "Four kinds of trouble")
        self.assertContains(self.client.get(reverse("core:about")), "Where the project stands")


class AdminConsoleTests(TestCase):
    def test_admin_pages(self):
        admin = User.objects.create_superuser(email="admin@example.com", password="Admin#1234", full_name="Admin")
        self.client.force_login(admin)
        for name in ("adminconsole:dashboard", "adminconsole:users", "adminconsole:models", "adminconsole:evaluations"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
