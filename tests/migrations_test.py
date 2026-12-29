#!/usr/bin/env python3
"""Unit and integration tests for migrations.py, research.py migrations, build.py, explorer.py, and check_integrity.py.

All fixtures are 100% synthetic/fictional.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from geocoder import Geocoder
import migrations as M


class TestPlaceNormalizationAndProximity(unittest.TestCase):
    def setUp(self):
        self.rules = {
            "geocoder": [
                ["Rivertown", 40.7000, -73.9000],
                ["Oakbrook", 40.7800, -73.9500],     # ~9.8 km from Rivertown (hospital/suburb hop)
                ["Farport", 41.5000, -73.0000],      # ~117 km from Rivertown (real move)
                ["Springfield", 39.7817, -89.6501],
                ["Chicago", 41.8781, -87.6298],
            ],
            "extra_region_states": {
                "Solaria": ["Norte", "Sur", "Centro"],
            },
        }
        self.gc = Geocoder(None, self.rules)

    def test_formatting_variants_match(self):
        ok, _ = M.places_match(
            "Springfield, Illinois",
            "Springfield, Sangamon, Illinois, United States",
            self.gc,
        )
        self.assertTrue(ok)

        ok2, _ = M.places_match(
            "Springfield, IL",
            "Springfield, Sangamon County, IL, USA",
            self.gc,
        )
        self.assertTrue(ok2)

    def test_county_vs_town_refinement_matches(self):
        ok, _ = M.places_match(
            "Sangamon County, Illinois, United States",
            "Springfield, Sangamon, Illinois, United States",
            self.gc,
        )
        self.assertTrue(ok)

    def test_broader_region_or_country_refinement_matches(self):
        ok_country, _ = M.places_match("Italy", "Naples, Campania, Italy", self.gc)
        self.assertTrue(ok_country)

        ok_state, _ = M.places_match("New York, United States", "Brooklyn, Kings, New York, United States", self.gc)
        self.assertTrue(ok_state)

    def test_short_range_hospital_hop_filtered_by_threshold(self):
        ok_default, dist = M.places_match("Rivertown, New York", "Oakbrook, New York", self.gc, threshold_km=35.0)
        self.assertTrue(ok_default)
        self.assertIsNotNone(dist)
        self.assertLess(dist, 15.0)

        ok_strict, _ = M.places_match("Rivertown, New York", "Oakbrook, New York", self.gc, threshold_km=5.0)
        self.assertFalse(ok_strict)

    def test_real_city_move_not_filtered(self):
        ok, dist = M.places_match("Rivertown, New York", "Farport, Connecticut", self.gc, threshold_km=35.0)
        self.assertFalse(ok)
        self.assertIsNotNone(dist)
        self.assertGreater(dist, 80.0)

    def test_distinct_uncached_towns_in_same_state_not_falsely_merged(self):
        # Both fall back to Illinois state centroid; must NOT be treated as 0 km match
        ok, dist = M.places_match("Oakridge, Illinois, United States", "Pineville, Illinois, United States", self.gc)
        self.assertFalse(ok)
        self.assertIsNone(dist)

    def test_strip_cemetery_and_plot(self):
        self.assertEqual(
            M._strip_cemetery_prefix("Oakwood Cemetery, Springfield, Illinois (Section 4, Grave 12)"),
            "Springfield, Illinois",
        )
        self.assertEqual(M._strip_cemetery_prefix("Section 20, Grave 3408"), "")

    def test_coincident_coords_across_admin1_border_match(self):
        # Cross-border metro or historical admin1 rename with coincident/close locality coords
        rules = {
            "geocoder": [
                ["Metrotown", 10.4880, -66.8790],
                ["Eastside", 10.4960, -66.8530],  # ~3 km away across admin1 border
            ]
        }
        gc = Geocoder(None, rules)
        ok, dist = M.places_match(
            "Metrotown, Distrito Capital, Venezuela",
            "Eastside, Miranda, Venezuela",
            gc,
            threshold_km=35.0,
        )
        self.assertTrue(ok)
        self.assertIsNotNone(dist)
        self.assertLess(dist, 10.0)

    def test_province_vs_region_canonicalization(self):
        # Two Sicilian provinces should classify as 'city' scope, not 'state'
        scope = M.classify_migration_scope(
            "Gela, Caltanissetta, Italy",
            "Naro, Agrigento, Italy",
            self.gc,
        )
        self.assertEqual(scope, "city")

        # Isla de Margarita canonicalizes to Nueva Esparta
        ok, _ = M.places_match(
            "Isla de Margarita, Venezuela",
            "Santa Ana, Nueva Esparta, Venezuela",
            self.gc,
        )
        self.assertTrue(ok)

    def test_parenthetical_hospital_does_not_misresolve_country(self):
        parsed = M.parse_place(
            "Queens, New York City, New York, USA (The Jamaica Hospital; res. Richmond Hill, NY)",
            self.gc,
        )
        self.assertEqual(parsed["country"], "United States")
        self.assertEqual(parsed["region"], "New York")

    def test_us_town_sharing_state_name_uses_rightmost_state(self):
        # Towns named after US states must resolve to the rightmost state, not the town's namesake state
        p1 = M.parse_place("Kansas, Edgar County, Illinois, United States", self.gc)
        self.assertEqual(p1["region"], "Illinois")
        self.assertEqual(p1["locality"], "kansas")

        p2 = M.parse_place("Washington, Daviess County, Indiana, United States", self.gc)
        self.assertEqual(p2["region"], "Indiana")
        self.assertEqual(p2["locality"], "washington")

        # Scope between Olney, IL and Kansas, IL is 'city', not 'state'
        self.assertEqual(
            M.classify_migration_scope("Olney, Illinois, United States", "Kansas, Illinois, United States", self.gc),
            "city",
        )


class TestGapDetectionAndInference(unittest.TestCase):
    def setUp(self):
        self.rules = {
            "living_cutoff_year": 1930,
            "living_max_gen": 1,
            "extra_region_states": {
                "Solaria": ["Norte", "Sur"],
            },
        }
        self.gc = Geocoder(None, self.rules)
        self.sources = {
            "src_vital": {"title": "Synthetic Vital Record", "url": "https://example.org/vital"},
            "src_career": {"title": "Synthetic City Directory", "url": "https://example.org/dir"},
            "own_private": {"title": "Private Family Email", "url": ""},
        }

    def test_sibling_date_window_and_multi_hop_inference(self):
        people = [
            {
                "id": "parent_a",
                "name": "Anton Berg",
                "gen": 3,
                "born": "1860",
                "birthplace": "Munich, Bavaria, Germany",
                "died": "1930",
                "deathplace": "Chicago, Illinois, United States",
                "sources": ["src_vital"],
            },
            {
                "id": "child_1",
                "name": "Clara Berg",
                "gen": 2,
                "born": "1885",
                "birthplace": "Munich, Bavaria, Germany",
                "died": "1960",
                "parents": [{"id": "parent_a", "status": "confirmed"}],
                "sources": ["src_vital"],
            },
            {
                "id": "child_2",
                "name": "Paul Berg",
                "gen": 2,
                "born": "1889",
                "birthplace": "Brooklyn, Kings, New York, United States",
                "died": "1965",
                "parents": [{"id": "parent_a", "status": "confirmed"}],
                "sources": ["src_vital"],
            },
        ]

        gaps = M.detect_migration_gaps(people, self.gc, self.rules)
        self.assertEqual(len(gaps), 2)  # generational Munich->Brooklyn + intra-life Munich->Chicago

        inferred = M.infer_migrations(people, self.gc, self.rules, sources=self.sources)
        self.assertIn("parent_a", inferred)
        migs = inferred["parent_a"]
        self.assertEqual(len(migs), 2)

        # Hop 1: Munich -> Brooklyn bounded tightly by siblings 1885-1889
        self.assertEqual(migs[0]["date"], "c. 1885–1889")
        self.assertEqual(migs[0]["from"], "Munich, Bavaria, Germany")
        self.assertEqual(migs[0]["to"], "Brooklyn, Kings, New York, United States")
        self.assertEqual(migs[0]["status"], "inferred")
        self.assertIn("1885", migs[0]["basis"])
        self.assertIn("1889", migs[0]["basis"])

        # Hop 2: Brooklyn -> Chicago (multi-hop chained from Brooklyn, not Munich!)
        self.assertEqual(migs[1]["from"], "Brooklyn, Kings, New York, United States")
        self.assertEqual(migs[1]["to"], "Chicago, Illinois, United States")
        self.assertEqual(migs[1]["status"], "inferred")

    def test_existing_migration_alias_suppresses_duplicate_gap(self):
        people = [
            {
                "id": "parent_b",
                "name": "Marco Conti",
                "gen": 3,
                "born": "1870",
                "birthplace": "Naples, Italy",
                "died": "1940",
                "migrations": [
                    {
                        "date": "1898",
                        "from": "Naples, Italy",
                        "to": "Brooklyn, New York",
                        "status": "confirmed",
                    }
                ],
                "sources": ["src_vital"],
            },
            {
                "id": "child_b",
                "name": "Rosa Conti",
                "gen": 2,
                "born": "1902",
                "birthplace": "Brooklyn, Kings, New York, United States",
                "died": "1980",
                "parents": [{"id": "parent_b", "status": "confirmed"}],
                "sources": ["src_vital"],
            },
        ]
        gaps = M.detect_migration_gaps(people, self.gc, self.rules)
        self.assertEqual(gaps, [])
        inferred = M.infer_migrations(people, self.gc, self.rules, sources=self.sources)
        self.assertEqual(inferred, {})

    def test_living_privacy_and_under13_exclusion(self):
        people = [
            {
                "id": "living_parent",
                "name": "Elena Solis",
                "gen": 1,
                "born": "1975",
                "birthplace": "Valera, Norte, Solaria",
                "living": True,
                "careers": [
                    {
                        "role": "Architect",
                        "years": "2010–present",
                        "place": "Sur, Solaria",
                        "confidence": "confirmed",
                        "source": "src_career",
                    }
                ],
                "sources": ["src_vital"],
            },
            {
                "id": "living_child_u13",
                "name": "Toby Solis",
                "gen": 0,
                "living": True,
                "under13": True,
                "parents": [{"id": "living_parent", "status": "confirmed"}],
                "sources": ["src_vital"],
            },
        ]
        inferred = M.infer_migrations(people, self.gc, self.rules, sources=self.sources)
        self.assertNotIn("living_child_u13", inferred)
        self.assertIn("living_parent", inferred)
        m = inferred["living_parent"][0]
        self.assertEqual(m["from"], "Norte, Solaria")
        self.assertEqual(m["to"], "Sur, Solaria")
        self.assertEqual(m["status"], "probable")
        self.assertEqual(m.get("sources"), ["src_career"])
        # Must pass strict living validator (including extra_region_states regex!)
        p_check = dict(people[0])
        p_check["migrations"] = inferred["living_parent"]
        errs = M.validate_person_migrations(p_check, self.sources, self.rules)
        self.assertEqual(errs, [])

    def test_military_theater_not_flagged_as_migration(self):
        people = [
            {
                "id": "vet",
                "name": "Arthur Vance",
                "gen": 2,
                "born": "1920",
                "birthplace": "Chicago, Illinois, United States",
                "died": "1995",
                "deathplace": "Chicago, Illinois, United States",
                "careers": [
                    {
                        "role": "U.S. Army Infantryman",
                        "category": "military",
                        "years": "1943–1945",
                        "place": "European Theater (WWII)",
                        "confidence": "confirmed",
                        "source": "src_career",
                    }
                ],
                "sources": ["src_vital"],
            }
        ]
        gaps = M.detect_migration_gaps(people, self.gc, self.rules)
        self.assertEqual(gaps, [])

    def test_undated_migration_does_not_false_flag_pre_move_child(self):
        people = [
            {
                "id": "p_it",
                "name": "Gino Rossi",
                "gen": 3,
                "born": "1870",
                "birthplace": "Naples, Italy",
                "died": "1945",
                "migrations": [
                    {"date": "", "from": "Naples, Italy", "to": "Brooklyn, New York, United States", "status": "confirmed"}
                ],
                "sources": ["src_vital"],
            },
            {
                "id": "c_it",
                "name": "Lucia Rossi",
                "gen": 2,
                "born": "1895",
                "birthplace": "Naples, Italy",
                "died": "1970",
                "parents": [{"id": "p_it", "status": "confirmed"}],
                "sources": ["src_vital"],
            },
        ]
        gaps = M.detect_migration_gaps(people, self.gc, self.rules)
        self.assertEqual(gaps, [])

    def test_military_career_without_category_not_flagged(self):
        people = [
            {
                "id": "vet2",
                "name": "Leo Vance",
                "gen": 2,
                "born": "1922",
                "birthplace": "Brooklyn, New York, United States",
                "died": "1998",
                "careers": [
                    {
                        "role": "U.S. Army Air Forces Sergeant",
                        "years": "1943–1945",
                        "place": "Paris, France",
                        "confidence": "confirmed",
                        "source": "src_career",
                    }
                ],
                "sources": ["src_vital"],
            }
        ]
        gaps = M.detect_migration_gaps(people, self.gc, self.rules)
        self.assertEqual(gaps, [])


class TestValidationAndMerge(unittest.TestCase):
    def setUp(self):
        self.rules = {"living_cutoff_year": 1930, "living_max_gen": 1}
        self.gc = Geocoder(None, self.rules)
        self.sources = {
            "src_pub": {"title": "Public Census", "url": "https://example.org/c"},
            "own_priv": {"title": "Private Email", "url": ""},
        }

    def test_validation_catches_privacy_and_schema_errors(self):
        # 1. under13 cannot have migrations
        errs_u13 = M.validate_person_migrations(
            {"id": "kid", "under13": True, "living": True, "migrations": [{"from": "Spain", "to": "Italy"}]},
            self.sources,
            self.rules,
        )
        self.assertTrue(any("under13" in e for e in errs_u13))

        # 2. living person with town/city or month/day date fails
        errs_lv = M.validate_person_migrations(
            {
                "id": "lv1",
                "living": True,
                "born": "1980",
                "migrations": [
                    {
                        "date": "14 May 2005",
                        "from": "Austin, Texas, United States",
                        "to": "California, United States",
                        "status": "confirmed",
                    }
                ],
            },
            self.sources,
            self.rules,
        )
        self.assertTrue(any("month/day" in e for e in errs_lv))
        self.assertTrue(any("Austin, Texas" in e for e in errs_lv))

        # 3. invalid status & private source fail
        errs_bad = M.validate_person_migrations(
            {
                "id": "dec1",
                "born": "1880",
                "died": "1950",
                "migrations": [
                    {"from": "Rome, Italy", "to": "Boston, MA", "status": "guessed", "sources": ["own_priv"]}
                ],
            },
            self.sources,
            self.rules,
        )
        self.assertTrue(any("invalid status" in e for e in errs_bad))
        self.assertTrue(any("private source" in e for e in errs_bad))

    def test_merge_upgrades_inferred_to_confirmed_by_proximity(self):
        existing = [
            {
                "date": "bef. 1905",
                "from": "Naples, Italy",
                "to": "Brooklyn, New York",
                "status": "inferred",
                "basis": "Born in Naples; child born in Brooklyn (1905).",
            }
        ]
        incoming = [
            {
                "date": "1901",
                "from": "Naples, Campania, Italy",
                "to": "Brooklyn, Kings, New York, United States",
                "status": "confirmed",
                "sources": ["src_pub"],
            }
        ]
        merged, added, upgraded = M.merge_migrations_list(existing, incoming, self.gc)
        self.assertEqual(len(merged), 1)
        self.assertEqual(added, 0)
        self.assertEqual(upgraded, 1)
        self.assertEqual(merged[0]["status"], "confirmed")
        self.assertEqual(merged[0]["date"], "1901")
        self.assertEqual(merged[0]["sources"], ["src_pub"])


class TestEndToEndPipeline(unittest.TestCase):
    def test_cli_infer_apply_build_explorer_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            out_dir = pathlib.Path(tmp) / "out"
            data_dir.mkdir()
            out_dir.mkdir()

            (data_dir / "site.json").write_text(json.dumps({"title": "Synthetic Tree", "root_ids": ["p_child"]}), encoding="utf-8")
            (data_dir / "site_rules.json").write_text(json.dumps({"living_cutoff_year": 1930, "living_max_gen": 0}), encoding="utf-8")
            (data_dir / "sources.json").write_text(
                json.dumps({"src_1": {"title": "Synthetic Registry", "url": "https://example.org/reg"}}),
                encoding="utf-8",
            )
            (data_dir / "people.json").write_text(
                json.dumps([
                    {
                        "id": "p_parent",
                        "name": "Lukas Weber",
                        "gen": 2,
                        "born": "1870",
                        "birthplace": "Berlin, Germany",
                        "died": "1940",
                        "deathplace": "Chicago, Illinois, United States",
                        "sources": ["src_1"],
                    },
                    {
                        "id": "p_child",
                        "name": "Anna Weber",
                        "gen": 1,
                        "born": "1900",
                        "birthplace": "Chicago, Illinois, United States",
                        "died": "1980",
                        "parents": [{"id": "p_parent", "status": "confirmed"}],
                        "sources": ["src_1"],
                    },
                ]),
                encoding="utf-8",
            )
            (data_dir / "SEARCH_LOG.md").write_text("# Search Log\n", encoding="utf-8")

            env = dict(os.environ, FAMILY_TREE_DATA=str(data_dir))
            patch_path = pathlib.Path(tmp) / "patch.json"

            # 1. Infer migrations & write patch
            res = subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "migrations", "--gaps", "--infer", "--patch-out", str(patch_path), "--json"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(res.stdout)
            self.assertEqual(payload["gaps_count"], 1)
            self.assertEqual(payload["inferred_migrations_count"], 1)
            self.assertTrue(patch_path.exists())

            # 2. Apply patch transactionally
            subprocess.run(
                [sys.executable, str(ENGINE_ROOT / "research.py"), "apply", str(patch_path)],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            updated_people = json.loads((data_dir / "people.json").read_text(encoding="utf-8"))
            parent_migs = next(p["migrations"] for p in updated_people if p["id"] == "p_parent")
            self.assertEqual(len(parent_migs), 1)
            self.assertEqual(parent_migs[0]["status"], "inferred")

            # 3. Verify build.py, explorer.py, and check_integrity.py succeed & emit inferred metadata
            subprocess.run([sys.executable, str(ENGINE_ROOT / "build.py"), "--data", str(data_dir), "--out", str(out_dir)], check=True, capture_output=True)
            self.assertIn("[inferred]", (out_dir / "PEOPLE.md").read_text(encoding="utf-8"))

            (out_dir / "api").mkdir()
            subprocess.run([sys.executable, str(ENGINE_ROOT / "explorer.py"), "--data", str(data_dir), "--out", str(out_dir)], check=True, capture_output=True)
            tree_data = json.loads((out_dir / "api" / "_tree_data.json").read_text(encoding="utf-8"))
            ev_list = tree_data["N"]["p_parent"]["ev"]
            self.assertEqual(len(ev_list), 1)
            self.assertEqual(ev_list[0][1], "Migration")
            self.assertEqual(ev_list[0][9]["st"], "inferred")
            self.assertIn("ba", ev_list[0][9])

            subprocess.run([sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(data_dir)], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
