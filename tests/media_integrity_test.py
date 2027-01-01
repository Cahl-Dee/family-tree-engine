#!/usr/bin/env python3
"""Unit tests for media manifest & annotation integrity guards in check_integrity.py."""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import check_integrity as ci  # noqa: E402


def _write_json(path: pathlib.Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _base_fixture(root: pathlib.Path) -> tuple[dict, dict, dict[str, dict]]:
    site = {"languages": ["en", "es"]}
    rules = {}
    people = [
        {"id": "dec1", "name": "Deceased One", "born": "1880", "died": "1917"},
        {"id": "dec2", "name": "Deceased Two", "born": "1927", "died": "1927"},
        {"id": "liv1", "name": "Living One", "born": "1985", "living": True},
        {"id": "kid1", "name": "Child One", "under13": True},
    ]
    by_id = {p["id"]: p for p in people}
    _write_json(root / "site.json", site)
    _write_json(root / "site_rules.json", rules)
    _write_json(root / "people.json", people)
    _write_json(root / "sources.json", {"s1": {"title": "Test"}})
    return site, rules, by_id


class TestMediaIntegrityGuards(unittest.TestCase):
    def test_duplicate_local_path_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            site, rules, by_id = _base_fixture(root)
            _write_json(
                root / "documents/external_manifest.json",
                [
                    {
                        "local_path": "documents/family_photos/a.jpg",
                        "title": "Photo A",
                        "title_es": "Foto A",
                        "kind": "photo",
                        "source_label": "Family archive",
                    },
                    {
                        "local_path": "documents/family_photos/a.jpg",
                        "title": "Photo A dup",
                        "title_es": "Foto A dup",
                        "kind": "photo",
                        "source_label": "Family archive",
                    },
                ],
            )
            errors: list[str] = []
            ci._check_media_and_annotations(root, site, rules, by_id, errors)
            self.assertTrue(any("Duplicate manifest entry" in e for e in errors), errors)

    def test_findagrave_duplicate_sha256_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            site, rules, by_id = _base_fixture(root)
            (root / "documents/findagrave").mkdir(parents=True, exist_ok=True)
            (root / "documents/findagrave/fg_a.jpg").write_bytes(b"\xff\xd8\xff\xe0identical-headstone-bytes")
            (root / "documents/findagrave/fg_b.jpg").write_bytes(b"\xff\xd8\xff\xe0identical-headstone-bytes")
            _write_json(
                root / "documents/findagrave_manifest.json",
                [
                    {
                        "local_path": "documents/findagrave/fg_a.jpg",
                        "title": "Headstone A",
                        "title_es": "Lápida A",
                        "kind": "headstone",
                        "source_label": "Find a Grave",
                    },
                    {
                        "local_path": "documents/findagrave/fg_b.jpg",
                        "title": "Headstone B",
                        "title_es": "Lápida B",
                        "kind": "headstone",
                        "source_label": "Find a Grave",
                    },
                ],
            )
            errors: list[str] = []
            ci._check_media_and_annotations(root, site, rules, by_id, errors)
            self.assertTrue(any("Duplicate Find a Grave image bytes" in e for e in errors), errors)

    def test_impossible_person_date_born_after_and_died_before(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            site, rules, by_id = _base_fixture(root)
            _write_json(
                root / "documents/external_manifest.json",
                [
                    {
                        "local_path": "documents/family_photos/group_1922.jpg",
                        "title": "Group 1922",
                        "title_es": "Grupo 1922",
                        "kind": "photo",
                        "date": "1922",
                        "person_ids": ["dec1", "dec2"],
                        "source_label": "Family archive",
                    },
                ],
            )
            errors: list[str] = []
            ci._check_media_and_annotations(root, site, rules, by_id, errors)
            self.assertTrue(any("dec1" in e and "died" in e for e in errors), errors)
            self.assertTrue(any("dec2" in e and "born" in e for e in errors), errors)

    def test_annotations_privacy_and_schema_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            site, rules, by_id = _base_fixture(root)
            _write_json(
                root / "documents/annotations.json",
                {
                    "documents/bad_scan.jpg": {
                        "title": {"en": "Scan"},
                        "summary": {"en": "Summary"},
                        "date": "",
                        "archive": "",
                        "lang": "it",
                        "people": ["dec1", "liv1", "kid1"],
                        "callouts": [
                            {"id": "c1", "box": [0.8, 0.2, 0.5, 0.2]},
                        ],
                    }
                },
            )
            errors: list[str] = []
            ci._check_media_and_annotations(root, site, rules, by_id, errors)
            joined = "\n".join(errors)
            self.assertIn("missing required field 'date'", joined)
            self.assertIn("missing required field 'archive'", joined)
            self.assertIn("non-canonical 2-letter lang 'it'", joined)
            self.assertIn("missing title.es", joined)
            self.assertIn("missing summary.es", joined)
            self.assertIn("liv1", joined)
            self.assertIn("kid1", joined)
            self.assertIn("out of [0, 1] range", joined)

    def test_manifest_completeness_and_headstone_kind(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            site, rules, by_id = _base_fixture(root)
            _write_json(
                root / "documents/external_manifest.json",
                [
                    {
                        "local_path": "documents/places/town.jpg",
                        "title": "Town view",
                        "kind": "photo",
                        "place": "Italy",
                    },
                    {
                        "local_path": "documents/family_photos/grandpa_headstone.jpg",
                        "title": "Grandpa headstone",
                        "title_es": "Lápida del abuelo",
                        "kind": "photo",
                        "source_label": "Family archive",
                    },
                ],
            )
            errors: list[str] = []
            ci._check_media_and_annotations(root, site, rules, by_id, errors)
            joined = "\n".join(errors)
            self.assertIn("missing title_es", joined)
            self.assertIn("missing source_label", joined)
            self.assertIn("explicit 'locality, country' place", joined)
            self.assertIn("missing medium", joined)
            self.assertIn("instead of 'headstone'", joined)


if __name__ == "__main__":
    unittest.main()
