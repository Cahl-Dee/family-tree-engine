#!/usr/bin/env python3
"""Unit tests for tools/init_tree.py."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from tools.init_tree import scaffold_tree


class InitTreeTest(unittest.TestCase):
    def test_scaffold_passes_integrity_and_build(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td)
            res = scaffold_tree(
                out_dir=out,
                family="Alder",
                root_name="Sam Alder",
                root_born="14 Mar 1982",
                root_place="Chicago, Illinois, United States",
                parents=[
                    "Arthur Alder|1948|2019|Chicago, Illinois, United States",
                    "Ruth Klein|1950||Boston, Massachusetts, United States",
                ],
                ancestors=[
                    "Heinrich Alder|1920|1995|Munich, Germany",
                ],
            )
            self.assertEqual(res["root_id"], "sam_alder")
            self.assertEqual(res["parent_ids"], ["arthur_alder", "ruth_klein"])
            self.assertEqual(res["ancestor_ids"], ["heinrich_alder"])
            self.assertTrue((out / "documents").is_dir())
            self.assertTrue((out / ".gitignore").is_file())
            self.assertTrue((out / "research_ledger.json").is_file())

            people = {p["id"]: p for p in json.loads((out / "people.json").read_text())}
            # Living root and living parent must have exact DOB and town stripped
            self.assertEqual(people["sam_alder"]["born"], "1982")
            self.assertNotIn("Chicago", people["sam_alder"]["birthplace"])
            self.assertIn("Illinois", people["sam_alder"]["birthplace"])
            self.assertEqual(people["ruth_klein"]["living"], True)
            self.assertNotIn("Boston", people["ruth_klein"]["birthplace"])
            self.assertIn("Massachusetts", people["ruth_klein"]["birthplace"])
            # Deceased parent and ancestor retain full place & dates
            self.assertEqual(people["arthur_alder"]["living"], False)
            self.assertEqual(people["arthur_alder"]["birthplace"], "Chicago, Illinois, United States")
            self.assertEqual(people["heinrich_alder"]["living"], False)
            self.assertEqual(people["heinrich_alder"]["gen"], 2)

            # Must pass check_integrity.py cleanly
            proc = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(out)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"check_integrity failed:\n{proc.stdout}")

            # Must build explorer.html cleanly
            exp = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "explorer.py"), "--data", str(out), "--out", str(out)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(exp.returncode, 0, f"explorer.py failed:\n{exp.stdout}")
            self.assertTrue((out / "explorer.html").is_file())

    def test_refuses_overwrite_without_flag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td)
            scaffold_tree(out_dir=out, family="Alder", root_name="Sam Alder")
            with self.assertRaises(FileExistsError):
                scaffold_tree(out_dir=out, family="Alder", root_name="Sam Alder")
            # Works with overwrite=True
            res = scaffold_tree(out_dir=out, family="Alder", root_name="Sam Alder", overwrite=True)
            self.assertEqual(res["root_id"], "sam_alder")

    def test_global_non_latin_and_international_places(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td)
            res = scaffold_tree(
                out_dir=out,
                family="Tanaka",
                root_name="田中太郎",
                root_place="Dublin, Ireland",
                name_order="family-first",
                parents=[
                    "田中花子|1955||Cork, County Cork, Ireland",
                ],
                ancestors=[
                    "田中一郎|1925|2001|Kyoto, Japan",
                ],
            )
            self.assertEqual(res["root_id"], "root")
            self.assertEqual(res["parent_ids"], ["parent"])
            self.assertEqual(res["ancestor_ids"], ["ancestor"])

            site = json.loads((out / "site.json").read_text())
            self.assertEqual(site["name_conventions"], {"default_order": "family-first"})

            people = {p["id"]: p for p in json.loads((out / "people.json").read_text())}
            # 2-part non-US living place strips city -> country only
            self.assertEqual(people["root"]["birthplace"], "Ireland")
            # 3-part non-US living place keeps region + country
            self.assertEqual(people["parent"]["birthplace"], "County Cork, Ireland")
            # Native script preserved
            self.assertEqual(people["root"]["name"], "田中太郎")
            self.assertEqual(people["ancestor"]["birthplace"], "Kyoto, Japan")

            proc = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(out)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"check_integrity failed:\n{proc.stdout}")


if __name__ == "__main__":
    unittest.main()
