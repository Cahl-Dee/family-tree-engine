#!/usr/bin/env python3
"""End-to-end invariant ('rules bite') test suite for family-tree-engine.

Invokes the real CLI entrypoints via subprocess to verify that every critical
privacy, media-safety, and integrity 'never' rule actively fails closed (non-zero exit).
"""
from __future__ import annotations

import json
import pathlib
import struct
import subprocess
import sys
import tempfile
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=str(ENGINE_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def _write_minimal_tree(root: pathlib.Path, people: list[dict], sources: dict | None = None) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "site.json").write_text(json.dumps({"title": "Rules Bite Test"}), encoding="utf-8")
    (root / "people.json").write_text(json.dumps(people, indent=2), encoding="utf-8")
    (root / "sources.json").write_text(
        json.dumps(sources or {"s1": {"title": "Public Civil Register"}}, indent=2),
        encoding="utf-8",
    )


class TestRulesBite(unittest.TestCase):
    def test_living_exact_dob_and_town_fail_check_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_minimal_tree(
                root,
                [
                    {
                        "id": "lv1",
                        "name": "Jordan Living",
                        "gen": 1,
                        "living": True,
                        "born": "14 May 1985",
                        "birthplace": "Springfield, Illinois, United States",
                        "sources": ["s1"],
                    }
                ],
            )
            p = _run_cli("check_integrity.py", "--data", str(root))
            self.assertNotEqual(p.returncode, 0, f"Expected non-zero exit for living exact DOB/town:\n{p.stdout}")

    def test_html_error_page_as_jpg_fails_check_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_minimal_tree(
                root,
                [
                    {
                        "id": "d1",
                        "name": "Clara Deceased",
                        "gen": 4,
                        "born": "1880",
                        "died": "1955",
                        "sources": ["s1"],
                    }
                ],
            )
            (root / "documents").mkdir()
            (root / "documents/scan.jpg").write_bytes(b"<!DOCTYPE html><html><body>Access Denied</body></html>")
            p = _run_cli("check_integrity.py", "--data", str(root))
            self.assertNotEqual(p.returncode, 0, f"Expected non-zero exit for HTML-as-JPG:\n{p.stdout}")
            self.assertIn("HTML/error page", p.stdout)

    def test_exif_gps_in_photo_fails_check_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_minimal_tree(
                root,
                [
                    {
                        "id": "d1",
                        "name": "Clara Deceased",
                        "gen": 4,
                        "born": "1880",
                        "died": "1955",
                        "sources": ["s1"],
                    }
                ],
            )
            (root / "photos").mkdir()
            # Minimal JPEG with EXIF GPSLatitude
            tiff = (
                b"II" + struct.pack("<HI", 42, 8)
                + struct.pack("<H", 1) + struct.pack("<HHII", 0x8825, 4, 1, 26) + struct.pack("<I", 0)
                + struct.pack("<H", 1) + struct.pack("<HHII", 0x0002, 5, 3, 0) + struct.pack("<I", 0)
            )
            exif = b"Exif\x00\x00" + tiff
            app1 = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif
            jpg = b"\xff\xd8" + app1 + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x00\xff\xd9"
            (root / "photos/house.jpg").write_bytes(jpg)
            p = _run_cli("check_integrity.py", "--data", str(root))
            self.assertNotEqual(p.returncode, 0, f"Expected non-zero exit for GPS photo:\n{p.stdout}")
            self.assertIn("EXIF GPS", p.stdout)

    def test_gedcom_cli_import_honors_private_flags_and_scrubs_names(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = pathlib.Path(td)
            ged = t / "in.ged"
            out_dir = t / "imported"
            ged.write_text(
                "\n".join([
                    "0 HEAD",
                    "1 GEDC",
                    "2 VERS 5.5.1",
                    "1 CHAR UTF-8",
                    "0 @I1@ INDI",
                    "1 NAME Alice /Quill/",
                    "1 BIRT",
                    "2 DATE 1890",
                    "1 _FLGS",
                    "2 __PRIVATE",
                    "0 @I2@ INDI",
                    "1 NAME Mary /Jones/, mother of Alice Quill",
                    "1 BIRT",
                    "2 DATE 1865",
                    "1 DEAT",
                    "2 DATE 1935",
                    "0 TRLR",
                ]) + "\n",
                encoding="utf-8",
            )
            p = _run_cli("tools/gedcom.py", "import", str(ged), "--out", str(out_dir), "--redact-living-places")
            self.assertEqual(p.returncode, 0, p.stdout)
            people = json.loads((out_dir / "people.json").read_text(encoding="utf-8"))
            mary = next(x for x in people if x.get("died") == "1935")
            alice = next(x for x in people if x["name"] == "Alice Quill")
            self.assertTrue(alice.get("living") and alice.get("private"))
            self.assertNotIn("Alice Quill", mary["name"])

    def test_ledger_refusal_as_not_found_fails_check_integrity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_minimal_tree(
                root,
                [
                    {
                        "id": "d1",
                        "name": "Clara Deceased",
                        "gen": 4,
                        "born": "1880",
                        "died": "1955",
                        "sources": ["s1"],
                    }
                ],
            )
            (root / "research_ledger.json").write_text(
                json.dumps({
                    "negative_archives": [
                        {"archive": "Portal", "status": "not_found", "reason": "HTTP 403 Cloudflare CAPTCHA"}
                    ]
                }),
                encoding="utf-8",
            )
            p = _run_cli("check_integrity.py", "--data", str(root))
            self.assertNotEqual(p.returncode, 0, f"Expected non-zero exit for refusal logged as not_found:\n{p.stdout}")
            self.assertIn("refusal/block", p.stdout)


if __name__ == "__main__":
    unittest.main()
