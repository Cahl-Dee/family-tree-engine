#!/usr/bin/env python3
"""Unit tests for tools/align_wipe.py."""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import align_wipe  # noqa: E402
import media_safety  # noqa: E402


class AlignWipeTests(unittest.TestCase):
    def test_fit_similarity_recovers_exact_scale_rotation_and_translation(self) -> None:
        # True transform: scale=2.0, angle=0 deg, shift (+100, +50)
        pairs = [
            {"mod": [10, 20], "hist": [120, 90]},
            {"mod": [110, 20], "hist": [320, 90]},
            {"mod": [60, 120], "hist": [220, 290]},
        ]
        fit = align_wipe.fit_similarity(pairs)
        self.assertAlmostEqual(fit["scale"], 2.0, places=5)
        self.assertAlmostEqual(fit["angle_deg"], 0.0, places=5)
        self.assertAlmostEqual(fit["rms_px"], 0.0, places=5)

    def test_check_coverage_detects_clean_vs_out_of_bounds(self) -> None:
        # 2x zoom centered in 200x200 -> 200x200 cleanly stays inside
        c_ok = align_wipe._inv_affine_coeffs((100, 100), (100, 100), 2.0, 0.0)
        cov_ok = align_wipe.check_coverage((200, 200), (200, 200), c_ok)
        self.assertTrue(cov_ok["clean_edges"])
        self.assertEqual(cov_ok["out_of_bounds"], [])

        # Large shift at 1x exposes black border
        c_bad = align_wipe._inv_affine_coeffs((100, 100), (180, 100), 1.0, 0.0)
        cov_bad = align_wipe.check_coverage((200, 200), (200, 200), c_bad)
        self.assertFalse(cov_bad["clean_edges"])
        self.assertGreater(len(cov_bad["out_of_bounds"]), 0)

    def test_align_image_writes_clean_jpeg_thumb_and_preview(self) -> None:
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")

        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            hist_p = d / "hist.jpg"
            mod_p = d / "mod.jpg"
            out_p = d / "aligned.jpg"
            th_p = d / "thumb.jpg"
            pv_p = d / "preview.jpg"
            Image.new("RGB", (640, 400), (120, 100, 80)).save(hist_p, "JPEG")
            Image.new("RGB", (800, 600), (60, 140, 180)).save(mod_p, "JPEG")

            meta = align_wipe.align_image(
                hist_p,
                mod_p,
                out_p,
                src_pt=(400, 300),
                dst_pt=(320, 200),
                scale=1.5,
                angle_deg=0.0,
                thumb_path=th_p,
                preview_path=pv_p,
            )
            self.assertEqual(meta["size"], [640, 400])
            self.assertTrue(meta["clean_edges"])
            self.assertTrue(out_p.exists() and out_p.stat().st_size > 0)
            self.assertTrue(th_p.exists() and th_p.stat().st_size > 0)
            self.assertTrue(pv_p.exists() and pv_p.stat().st_size > 0)
            self.assertEqual(media_safety.detect_media_format(out_p.read_bytes()[:32]), "jpeg")


if __name__ == "__main__":
    unittest.main()
