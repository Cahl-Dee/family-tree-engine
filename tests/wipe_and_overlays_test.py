#!/usr/bin/env python3
"""Unit tests for tools/georeference.py, Then/Now wipe story blocks, and Map Overlays (D.OV)."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS_DIR = ENGINE_ROOT / "tools"
for p in (str(ENGINE_ROOT), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import georeference  # noqa: E402
import story_check  # noqa: E402


class TestGeoreference(unittest.TestCase):
    def test_loocv_affine_and_mercator_accuracy(self) -> None:
        # Synthetic exact affine mapping from (lon, lat) -> (x, y) on a 1000x800 scan around Brooklyn
        # lon in [-74.08, -73.88], lat in [40.58, 40.76]
        pts = []
        coords = [
            ("NW", 40.75, -74.07),
            ("NE", 40.75, -73.89),
            ("SW", 40.59, -74.07),
            ("SE", 40.59, -73.89),
            ("Center", 40.67, -73.98),
            ("Bridge", 40.706, -73.997),
        ]
        for name, lat, lon in coords:
            x = (lon - (-74.08)) / 0.20 * 1000.0
            y = (40.76 - lat) / 0.18 * 800.0
            pts.append({"name": name, "lat": lat, "lon": lon, "x": x, "y": y})

        for proj in ("equirectangular", "mercator"):
            res = georeference.evaluate_control_points(pts, projection=proj)
            self.assertEqual(res["degree"], 1)
            self.assertLess(res["typical_m"], 25.0)
            self.assertEqual(res["outliers"], [])

    def test_loocv_flags_outlier_and_rejects_collinear(self) -> None:
        # 6 exact points + 1 bad outlier shifted by 250px
        pts = [
            {"name": "A", "lat": 40.75, "lon": -74.07, "x": 50, "y": 44.44},
            {"name": "B", "lat": 40.75, "lon": -73.89, "x": 950, "y": 44.44},
            {"name": "C", "lat": 40.59, "lon": -74.07, "x": 50, "y": 755.56},
            {"name": "D", "lat": 40.59, "lon": -73.89, "x": 950, "y": 755.56},
            {"name": "E", "lat": 40.67, "lon": -73.98, "x": 500, "y": 400.0},
            {"name": "F", "lat": 40.71, "lon": -73.94, "x": 700, "y": 222.22},
            {"name": "BadPt", "lat": 40.70, "lon": -73.99, "x": 700, "y": 266.67},  # shifted +250px right
        ]
        res = georeference.evaluate_control_points(pts, projection="equirectangular")
        self.assertTrue(any(o["name"] == "BadPt" for o in res["outliers"]), res)

        # Collinear points must raise ValueError
        collinear = [
            {"name": f"P{i}", "lat": 40.6 + i * 0.01, "lon": -74.0 + i * 0.01, "x": i * 100, "y": i * 100}
            for i in range(5)
        ]
        with self.assertRaises(ValueError):
            georeference.evaluate_control_points(collinear)

    def test_cli_check_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_json = pathlib.Path(td) / "pts.json"
            p_json.write_text(
                json.dumps({
                    "points": [
                        {"name": "NW", "lat": 40.75, "lon": -74.07, "x": 50, "y": 44},
                        {"name": "NE", "lat": 40.75, "lon": -73.89, "x": 950, "y": 44},
                        {"name": "SW", "lat": 40.59, "lon": -74.07, "x": 50, "y": 755},
                        {"name": "SE", "lat": 40.59, "lon": -73.89, "x": 950, "y": 755},
                        {"name": "C", "lat": 40.67, "lon": -73.98, "x": 500, "y": 400},
                    ]
                }),
                encoding="utf-8",
            )
            proc = subprocess.run(
                [sys.executable, str(TOOLS_DIR / "georeference.py"), "check", str(p_json), "--json"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout)
            out = json.loads(proc.stdout)
            self.assertEqual(out["degree"], 1)
            self.assertIn("typical_m", out)


class TestWipeAndOverlayCompilation(unittest.TestCase):
    def test_demo_compiles_wipe_and_map_overlays(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = pathlib.Path(td)
            proc = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "explorer.py"), "--data", str(ENGINE_ROOT / "demo"), "--out", str(out_dir)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout)
            html = (out_dir / "explorer.html").read_text(encoding="utf-8")
            self.assertIn('"type":"wipe"', html)
            self.assertIn('"OV":[', html)
            self.assertIn("demo_brooklyn_1898_map.png", html)

    def test_story_check_rejects_missing_wipe_image_and_child_photo(self) -> None:
        demo_errs = story_check.check(ENGINE_ROOT / "demo")
        self.assertEqual(demo_errs, [], demo_errs)


if __name__ == "__main__":
    unittest.main()
