"""Engine tests: run with  python manage.py test engine  (uses the benign files in samples_demo/)."""
from pathlib import Path

import numpy as np
from django.test import SimpleTestCase

from engine.ipm import generate_ipm, markov_matrix
from engine.packing import analyse_packing
from engine.pe_parser import InvalidPEError, parse_pe, shannon_entropy
from engine.pipeline import analyse
from engine.static_features import FEATURE_NAMES, extract_static_features

DEMO = Path(__file__).resolve().parents[1] / "samples_demo"
CLEAN = DEMO / "launcher-64.exe"
PACKED = DEMO / "launcher-64-packed-demo.exe"


class ParserTests(SimpleTestCase):
    def test_metadata_is_header_plus_section_table(self):
        r = parse_pe(str(CLEAN))
        n = r["header"]["number_of_sections"]
        self.assertGreater(r["metadata_len"], 24 + 40 * n)
        self.assertEqual(r["metadata_bytes"][:4], b"PE\x00\x00")

    def test_rejects_non_pe(self):
        with self.assertRaises(InvalidPEError):
            parse_pe(data=b"not a pe file at all" * 10)

    def test_entropy_bounds(self):
        self.assertEqual(shannon_entropy(b""), 0.0)
        self.assertEqual(shannon_entropy(b"\x00" * 100), 0.0)
        self.assertAlmostEqual(shannon_entropy(bytes(range(256))), 8.0, places=6)


class IPMTests(SimpleTestCase):
    def test_shape_and_rows_are_probabilities(self):
        m = markov_matrix(bytes([1, 2, 1, 2, 1, 3]))
        self.assertEqual(m.shape, (256, 256))
        self.assertAlmostEqual(float(m[1].sum()), 1.0, places=6)
        self.assertAlmostEqual(float(m[1, 2]), 2 / 3, places=6)

    def test_ipm_uint8(self):
        ipm = generate_ipm(parse_pe(str(CLEAN))["metadata_bytes"])
        self.assertEqual((ipm.shape, ipm.dtype), ((256, 256), np.uint8))
        self.assertGreater(int((ipm > 0).sum()), 10)


class PackingTests(SimpleTestCase):
    def test_clean_launcher_is_not_packed(self):
        p = analyse_packing(parse_pe(str(CLEAN)))
        self.assertFalse(p["is_packed"])

    def test_packed_demo_is_packed_with_reasons(self):
        p = analyse_packing(parse_pe(str(PACKED)))
        self.assertTrue(p["is_packed"])
        self.assertGreaterEqual(p["score"], 50)
        self.assertEqual(p["packer_hint"], "UPX")
        self.assertTrue({"R1", "R2", "R3"} <= {r["code"] for r in p["reasons"]})


class FeatureTests(SimpleTestCase):
    def test_48_finite_features(self):
        parsed = parse_pe(str(PACKED))
        v = extract_static_features(parsed, analyse_packing(parsed))
        self.assertEqual(len(FEATURE_NAMES), 48)
        self.assertEqual(v.shape, (48,))
        self.assertTrue(np.isfinite(v).all())


class PipelineTests(SimpleTestCase):
    def test_static_mode_result(self):
        r = analyse(str(CLEAN))
        for key in ("sha256", "sections", "packing", "static_features", "timings_ms"):
            self.assertIn(key, r)
        self.assertEqual(len(r["static_features"]), 48)
