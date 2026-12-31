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

    def test_ancestor_without_parent_connects_and_marks_deceased(self) -> None:
        from privacy_rules import is_living_privacy

        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td)
            res = scaffold_tree(
                out_dir=out,
                family="Thomas",
                root_name="Alex Thomas",
                root_place="Sydney, New South Wales, Australia",
                ancestors=[
                    "John Thomas|1920||Shellharbour, New South Wales, Australia",
                ],
            )
            self.assertEqual(res["parent_ids"], ["parent_placeholder"])
            self.assertEqual(res["ancestor_ids"], ["john_thomas"])

            people = {p["id"]: p for p in json.loads((out / "people.json").read_text())}
            # Graph is connected: root -> parent_placeholder -> john_thomas
            self.assertEqual(people["alex_thomas"]["parents"][0]["id"], "parent_placeholder")
            self.assertEqual(people["parent_placeholder"]["parents"][0]["id"], "john_thomas")
            # Undated deceased ancestor is NOT redacted as living
            self.assertEqual(people["john_thomas"]["died"], "deceased")
            self.assertFalse(is_living_privacy(people["john_thomas"], {}))

            # research.py --data apply --schema works
            sc = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "apply", "--schema"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(sc.returncode, 0, sc.stderr)
            schema_obj = json.loads(sc.stdout)
            self.assertIn("upsert_people", schema_obj)
            self.assertIn("exhausted_searches", schema_obj["add_ledger"])
            self.assertIn("person_id", schema_obj["upgrade_links"][0])
            self.assertIn("target_id", schema_obj["upgrade_links"][0])
            self.assertIn("rel_type", schema_obj["upgrade_links"][0])

            # research.py --data apply handles exhausted_searches + missing SEARCH_LOG.md
            patch = {
                "add_ledger": {
                    "exhausted_searches": [
                        {"target": "John Thomas", "archive": "Trove 1950-1960", "result": "checked"}
                    ]
                },
                "append_search_log": {
                    "heading": "Test pass",
                    "rows": [{"where": "Trove", "query": "John Thomas", "result": "1 hit"}],
                },
            }
            patch_file = out / "patch.json"
            patch_file.write_text(json.dumps(patch), encoding="utf-8")
            ap = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "--data", str(out), "apply", str(patch_file)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ap.returncode, 0, f"apply failed:\n{ap.stdout}\n{ap.stderr}")
            ledger = json.loads((out / "research_ledger.json").read_text())
            self.assertEqual(len(ledger["exhausted_searches"]), 1)
            self.assertEqual(ledger["exhausted_searches"][0]["target"], "John Thomas")
            self.assertTrue((out / "SEARCH_LOG.md").is_file())
            self.assertIn("Test pass", (out / "SEARCH_LOG.md").read_text())

            # --data works AFTER subcommand, and exhausted_searches is indexed & visible in check-log
            cl = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "check-log", "Trove", "--data", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(cl.returncode, 0, f"check-log failed:\n{cl.stdout}\n{cl.stderr}")
            self.assertIn("Trove 1950-1960", cl.stdout)

            # research.py plan --data excludes living people and emits global web_search_query + Trove
            pl = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "plan", "--data", str(out), "--json"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(pl.returncode, 0, f"plan failed:\n{pl.stdout}\n{pl.stderr}")
            plan_data = json.loads(pl.stdout)
            target_ids = [t["id"] for t in plan_data["targets"]]
            self.assertEqual(target_ids, ["john_thomas"])
            self.assertIn("web_search_query", plan_data["targets"][0]["search_urls"])
            self.assertIn("trove", plan_data["targets"][0]["search_urls"])

            # Small-town geocoding gap warns by default (exit 0) and fails with --strict-geo
            # Add an uncached rural town to verify soft vs strict behavior
            people_list = json.loads((out / "people.json").read_text())
            people_list[2]["birthplace"] = "Annascaul, County Kerry, Ireland"
            (out / "people.json").write_text(json.dumps(people_list, indent=2) + "\n")
            soft = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(soft.returncode, 0, f"soft geo check failed:\n{soft.stdout}\n{soft.stderr}")
            self.assertIn("Geocoding gap", soft.stderr)
            strict = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(out), "--strict-geo"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(strict.returncode, 1)

    def test_infer_country_avoids_substring_false_positives(self) -> None:
        import research_index as ri

        cases = [
            ("Kentucky, USA", "USA"),
            ("Lausanne, Switzerland", "Switzerland"),
            ("Rome, Georgia, United States", "USA"),
            ("Naples, Florida, USA", "USA"),
            ("Victoria, British Columbia, Canada", "Canada"),
            ("London, Ontario, Canada", "Canada"),
            ("Perth, Scotland, United Kingdom", "United Kingdom"),
            ("Canterbury, Kent, England", "United Kingdom"),
            ("Shellharbour, New South Wales, Australia", "Australia"),
            ("Galicia, Poland", "Poland"),
            ("Porto Alegre, Brazil", "Brazil"),
            ("Valencia, Carabobo, Venezuela", "Venezuela"),
            ("Bucharest, Romania", "Romania"),
        ]
        for place, expected in cases:
            self.assertEqual(ri.infer_country(place), expected, f"infer_country({place!r})")

    def test_apply_iso_dob_rejected_and_uncited_deep_lineage_warns(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = pathlib.Path(td)
            scaffold_tree(out_dir=out, family="Alder", root_name="Sam Alder", root_born="1982")

            # ISO living DOB must be rejected at apply time
            bad_patch = out / "bad.json"
            bad_patch.write_text(json.dumps({
                "upsert_people": [{"id": "sam_alder", "born": "1982-05-12"}]
            }), encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "apply", str(bad_patch), "--data", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("Privacy violation", bad.stderr)

            # Uncited gen>=3 confirmed parents triggers anti-hallucination warning (not error)
            deep_patch = out / "deep.json"
            deep_patch.write_text(json.dumps({
                "upsert_people": [
                    {"id": "great_grandpa", "name": "Great Grandpa", "gen": 3, "living": False, "died": "1950",
                     "parents": [{"id": "gg_grandpa", "status": "confirmed"}], "sources": ["src_family_seed"]},
                    {"id": "gg_grandpa", "name": "GG Grandpa", "gen": 4, "living": False, "died": "1910",
                     "sources": ["src_family_seed"]},
                ]
            }), encoding="utf-8")
            ok = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "apply", str(deep_patch), "--data", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ok.returncode, 0, ok.stderr)
            ci = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ci.returncode, 0, ci.stderr)
            self.assertIn("Uncited deep lineage", ci.stderr)

            # Marking the source as oral_testimony clears the uncited warning
            srcs = json.loads((out / "sources.json").read_text())
            srcs["src_family_seed"].update({
                "type": "oral_testimony",
                "informant": "Sam Alder",
                "recorded": "2026",
            })
            (out / "sources.json").write_text(json.dumps(srcs, indent=2) + "\n")
            ci2 = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ci2.returncode, 0, ci2.stderr)
            self.assertNotIn("Uncited deep lineage", ci2.stderr)

    def test_gedcom_import_undated_deat_y_and_scaffold(self) -> None:
        from privacy_rules import is_living_privacy

        ged = (
            "0 HEAD\n1 SOUR TEST\n1 GEDC\n2 VERS 5.5.1\n1 CHAR UTF-8\n"
            "0 @I1@ INDI\n1 NAME Alex /Thomas/\n1 BIRT\n2 DATE 1985\n1 FAMC @F1@\n"
            "0 @I2@ INDI\n1 NAME Arthur /Thomas/\n1 BIRT\n2 DATE 1925\n1 DEAT Y\n1 FAMS @F1@\n"
            "0 @I3@ INDI\n1 NAME Mary /Thomas/\n1 BIRT\n2 DATE 1927\n1 BURI\n2 PLAC Sydney, Australia\n1 FAMS @F1@\n"
            "0 @F1@ FAM\n1 HUSB @I2@\n1 WIFE @I3@\n1 CHIL @I1@\n"
            "0 TRLR\n"
        )
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            ged_path = root / "sample.ged"
            ged_path.write_text(ged, encoding="utf-8")
            out = root / "repo"
            proc = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "tools/gedcom.py"), "import", str(ged_path), "--out", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")
            self.assertTrue((out / "research_ledger.json").is_file())
            self.assertTrue((out / ".gitignore").is_file())
            self.assertTrue((out / "documents").is_dir())
            people = {p["name"]: p for p in json.loads((out / "people.json").read_text())}
            arthur = people["Arthur Thomas"]
            mary = people["Mary Thomas"]
            self.assertEqual(arthur["living"], False)
            self.assertTrue(arthur.get("died"))
            self.assertFalse(is_living_privacy(arthur, {}))
            self.assertEqual(mary["living"], False)
            self.assertEqual(mary["died"], "deceased")
            self.assertFalse(is_living_privacy(mary, {}))

            # Building explorer.html must NOT leak "dd":"deceased" into the UI
            exp = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "explorer.py"), "--data", str(out), "--out", str(out)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(exp.returncode, 0, f"{exp.stdout}\n{exp.stderr}")
            html = (out / "explorer.html").read_text(encoding="utf-8")
            self.assertNotIn('"dd":"deceased"', html)
            self.assertNotIn('"dd": "deceased"', html)


if __name__ == "__main__":
    unittest.main()
