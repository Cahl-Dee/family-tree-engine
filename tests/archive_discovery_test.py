#!/usr/bin/env python3
"""Unit tests for the 3-layer archive discovery & scoped-exhaustion workflow."""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ENGINE_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE_DIR))

import check_integrity  # noqa: E402


class TestArchiveDiscoveryWorkflow(unittest.TestCase):
    def test_archive_catalog_schema_and_attribution(self):
        cat_path = ENGINE_DIR / "archive_catalog.json"
        self.assertTrue(cat_path.is_file(), "archive_catalog.json should exist")
        cat = json.loads(cat_path.read_text(encoding="utf-8"))
        self.assertIn("never treat this catalog as exhaustive", cat.get("_notice", "").lower())
        self.assertIn("attribution", cat)
        self.assertTrue(cat["attribution"].get("repositories"))
        self.assertEqual(len(cat.get("channels", [])), 8)
        for country in ("United States", "Italy", "Germany", "Switzerland", "Venezuela"):
            self.assertIn(country, cat.get("countries", {}))
            self.assertGreater(len(cat["countries"][country]), 0)

    def test_discover_and_apply_discovered_archives_and_scoped_exhaustion(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp)
            shutil.copytree(ENGINE_DIR / "demo", data / "tree")
            tree = data / "tree"

            # 1. Discover by freeform place string
            res = subprocess.run(
                [sys.executable, str(ENGINE_DIR / "research.py"), "--data", str(tree), "discover", "Cumanacoa, Sucre, Venezuela", "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(res.stdout)
            self.assertEqual(payload["country"], "Venezuela")
            self.assertIn("not exhaustive", payload["baseline_notice"].lower())
            self.assertEqual(len(payload["channels"]), 8)
            self.assertEqual(len(payload["unexplored_channels"]), 8)
            self.assertTrue(any("indicegenealogico" in b["url"] for b in payload["baseline_archives"]))
            self.assertTrue(any("archivo parroquial" in q["query"] for q in payload["discovery_queries"]))

            # 2. Apply patch adding discovered_archives + scoped negative_archive with unexplored_channels
            patch = {
                "add_ledger": {
                    "discovered_archives": [
                        {
                            "archive": "Synthetic Regional Moravian Register",
                            "url": "https://example.org/moravian-registers",
                            "region": "Illinois, United States",
                            "channels": ["religious_parish"],
                            "notes": "Digitized congregation books 1850-1920",
                        }
                    ],
                    "negative_archives": [
                        {
                            "archive": "Synthetic County Vital Index 1880-1900",
                            "branch": "testbranch",
                            "target": "Jane Doe",
                            "status": "exhausted_negative",
                            "gap_or_next": "Check church registers",
                            "unexplored_channels": ["religious_parish", "property_probate_court"],
                        }
                    ],
                }
            }
            patch_path = data / "patch.json"
            patch_path.write_text(json.dumps(patch), encoding="utf-8")
            subprocess.run(
                [sys.executable, str(ENGINE_DIR / "research.py"), "--data", str(tree), "apply", str(patch_path)],
                capture_output=True,
                text=True,
                check=True,
            )
            # Re-applying same patch should dedupe discovered_archives
            subprocess.run(
                [sys.executable, str(ENGINE_DIR / "research.py"), "--data", str(tree), "apply", str(patch_path)],
                capture_output=True,
                text=True,
                check=True,
            )
            ledger = json.loads((tree / "research_ledger.json").read_text(encoding="utf-8"))
            self.assertEqual(len(ledger.get("discovered_archives", [])), 1)

            # 3. Subsequent discover for Illinois surfaces the newly discovered archive first
            res2 = subprocess.run(
                [sys.executable, str(ENGINE_DIR / "research.py"), "--data", str(tree), "discover", "West Salem, Edwards County, Illinois", "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            payload2 = json.loads(res2.stdout)
            self.assertEqual(payload2["baseline_archives"][0]["origin"], "discovered_archives")
            self.assertEqual(payload2["baseline_archives"][0]["url"], "https://example.org/moravian-registers")

            # 4. check_integrity flags overbroad exhaustion claims, allows scoped ones
            errs, warns = [], []
            check_integrity._check_research_ledger(tree, errs, warns)
            self.assertEqual(errs, [])
            self.assertFalse(any("overbroad exhaustion" in w for w in warns))

            ledger["negative_archives"].append({
                "archive": "all online sources",
                "branch": "testbranch",
                "target": "John Doe",
                "result": "Exhausted all online options; nothing else exists online.",
                "status": "exhausted_negative",
            })
            (tree / "research_ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
            errs2, warns2 = [], []
            check_integrity._check_research_ledger(tree, errs2, warns2)
            self.assertTrue(any("overbroad exhaustion" in w for w in warns2))

            # 5. P0-1 regression: discover by person ID (not just place string) must not crash
            people = json.loads((tree / "people.json").read_text(encoding="utf-8"))
            first_pid = people[0]["id"]
            res_pid = subprocess.run(
                [sys.executable, str(ENGINE_DIR / "research.py"), "--data", str(tree), "discover", first_pid, "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(json.loads(res_pid.stdout)["person_id"], first_pid)

            # 6. P1-1 regression: gap_or_next refusal & overbroad exhaustion checks
            ledger["negative_archives"] = [{
                "archive": "Example Portal",
                "branch": "testbranch",
                "target": "Jane Doe",
                "status": "not_found",
                "gap_or_next": "Blocked by Cloudflare Turnstile 403",
            }]
            (tree / "research_ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
            errs3, warns3 = [], []
            check_integrity._check_research_ledger(tree, errs3, warns3)
            self.assertTrue(any("refusal/block" in e for e in errs3))

            # 7. P1-2 regression: regional_and_community matching for Lebanon & Jamaica
            for place_q in ("Bsharri, Mount Lebanon, Ottoman Syria", "Kingston, Jamaica"):
                res_r = subprocess.run(
                    [sys.executable, str(ENGINE_DIR / "research.py"), "--data", str(tree), "discover", place_q, "--json"],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                pr = json.loads(res_r.stdout)
                self.assertGreater(len(pr["baseline_archives"]), 0, f"Expected regional archives for {place_q}")

    def test_multi_ancestry_privacy_and_orthography_regressions(self):
        import privacy_rules
        import research_index as ri
        import research

        # P0-3: spaceless CJK & single-word South Asian living names must be detected & scrubbed
        self.assertTrue(privacy_rules.find_living_name_mentions("Mother of 陳美玲", ["陳美玲"]))
        self.assertTrue(privacy_rules.find_living_name_mentions("佐藤健一の母", ["佐藤健一"]))
        self.assertTrue(privacy_rules.find_living_name_mentions("Daughter of Ramasamy", ["Ramasamy"]))
        self.assertNotIn("陳美玲", privacy_rules.scrub_living_names_from_text("Mother of 陳美玲", ["陳美玲"]))

        # P1-3: Ukrainian 'ї' preserved across fold() for SQLite unicode61 FTS5 compatibility
        self.assertEqual(ri.fold("Київ"), "київ")

        # P1-4: German ASCII umlauts & Mohamed transliteration expansion
        self.assertIn("forster", research.expand_terms("Foerster", folded_groups=[]))
        self.assertIn("buschlen", research.expand_terms("Bueschlen", folded_groups=[]))
        self.assertIn("mohammed", research.expand_terms("Mohamed", folded_groups=[]))

        # P1-5: Historical polities infer_country
        self.assertEqual(ri.infer_country("Braunschweig, Duchy of Braunschweig"), "Germany")
        self.assertEqual(ri.infer_country("Bsharri, Mount Lebanon, Ottoman Syria"), "Lebanon")


if __name__ == "__main__":
    unittest.main()
