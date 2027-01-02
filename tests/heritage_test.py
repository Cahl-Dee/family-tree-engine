#!/usr/bin/env python3
"""Optional multi-heritage fields: validation, privacy, historical place names, locales.

All fixtures are 100% synthetic/fictional.
"""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

import heritage as H
from privacy_rules import site_languages

PERSON = {
    "id": "p",
    "native_name": {"text": "ਕਿਰਨ", "lang": "pa"},
    "house_or_patronymic": {"type": "clan", "value": "Sandhu"},
    "lineage_tags": [{"label": "Pind", "value": "Fictional Village"}],
    "born_orig_date": "Vaisakh 1963 Bikrami",
    "birthplace_precision": "region",
    "notes_hi": ["काल्पनिक"],
}


class Privacy(unittest.TestCase):
    def test_child_gets_the_name_only(self):
        self.assertEqual(set(H.person_fields(PERSON, living=True, child=True)), {"nn"})

    def test_living_adult_gets_names_only(self):
        self.assertEqual(set(H.person_fields(PERSON, living=True, child=False)), {"nn", "hp"})

    def test_deceased_gets_everything(self):
        self.assertEqual(set(H.person_fields(PERSON, living=False, child=False)),
                         {"nn", "hp", "lt", "bpx", "bod", "l10n"})

    def test_living_event_has_no_date_text_or_place(self):
        event = {"date": "1947", "from": "Lyallpur, British India", "orig_date": "x", "category": "refuge"}
        self.assertEqual(H.event_meta(event, living=True), {"cat": "refuge"})

    def test_person_without_the_fields_is_unchanged(self):
        self.assertEqual(H.person_fields({"id": "q"}, living=False, child=False), {})


class BirthOrder(unittest.TestCase):
    def test_published_for_adults_but_not_children(self):
        person = {"id": "x", "birth_order": 2}
        self.assertEqual(H.person_fields(person, living=True, child=False), {"bo": 2})
        self.assertEqual(H.person_fields(person, living=True, child=True), {})

    def test_bad_value_is_reported(self):
        for bad in (0, "1", True):
            self.assertTrue(H.validate_person({"id": "x", "birth_order": bad}))


class HistoricalPlaces(unittest.TestCase):
    def test_renamed_city(self):
        self.assertEqual(H.current_name("Bombay, British India", "1920"), "Mumbai")

    def test_record_after_rename_is_left_alone(self):
        self.assertEqual(H.current_name("Bombay, India", "2001"), "")

    def test_same_word_elsewhere_does_not_match(self):
        self.assertEqual(H.current_name("Bombay, New York, United States", "1920"), "")
        self.assertEqual(H.current_name("Montgomery, Alabama", "1920"), "")


class Validation(unittest.TestCase):
    def test_bad_values_are_reported(self):
        errs = H.validate_person({"id": "p", "single_name": "yes", "birthplace_precision": "street",
                                  "lineage_tags": [{"label": "Gotra"}],
                                  "migrations": [{"category": "holiday"}]})
        self.assertEqual(len(errs), 4)

    def test_oral_testimony_needs_informant_and_date(self):
        self.assertEqual(len(H.validate_source("s", {"type": "oral_testimony"})), 2)
        self.assertEqual(H.validate_source("s", {"type": "oral_testimony", "informant": "A", "recorded": "2012"}), [])
        self.assertEqual(H.validate_source("s", {"type": "civil_vital"}), [])

    def test_cousin_marriage_is_not_a_cycle(self):
        def p(i, *parents):
            return {"id": i, "parents": [{"id": x} for x in parents]}
        tree = [p("a"), p("b", "a"), p("c", "a"), p("d", "b"), p("e", "c"), p("f", "d", "e")]
        self.assertEqual(H.parent_cycles(tree), [])
        self.assertTrue(H.parent_cycles(tree + [p("g", "h"), p("h", "g")]))

    def test_deep_tree_does_not_recurse(self):
        chain = [{"id": str(i), "parents": [{"id": str(i + 1)}]} for i in range(5000)]
        self.assertEqual(H.parent_cycles(chain), [])


class Locales(unittest.TestCase):
    def test_listed_locales_follow_en_and_es(self):
        self.assertEqual(site_languages({"languages": ["en", "es", "ta", "zz"]}), ["en", "es", "ta"])

    def test_locale_files_are_well_formed(self):
        for path in (ENGINE_ROOT / "locales").glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(data["name"], path.name)
            self.assertTrue(all(isinstance(v, str) and v for v in data["ui"].values()), path.name)


class KinshipPackDetection(unittest.TestCase):
    def test_hidden_by_default_when_no_south_asia_signals(self):
        people = [
            {"id": "a", "birthplace": "Padula, Salerno, Italy", "deathplace": "Chicago, Illinois, United States"},
            {"id": "b", "birthplace": "Caracas, Venezuela", "native_name": {"text": "Κατερίνα", "lang": "el"}},
        ]
        self.assertEqual(H.resolve_kinship_packs({"languages": ["en", "es"]}, people, ["en", "es"]), [])

    def test_false_positive_places_stay_hidden(self):
        people = [
            {"id": "a", "birthplace": "Bombay, New York, United States"},
            {"id": "b", "birthplace": "Delhi, New York, United States"},
            {"id": "c", "birthplace": "Montgomery, Alabama, United States"},
            {"id": "d", "birthplace": "Indianapolis, Indiana, United States"},
        ]
        self.assertEqual(H.resolve_kinship_packs({}, people, ["en"]), [])

    def test_detected_from_site_languages(self):
        self.assertIsNone(H.resolve_kinship_packs({"languages": ["en", "ta"]}, [], ["en", "ta"]))

    def test_detected_from_native_name_lang_or_script(self):
        self.assertIsNone(H.resolve_kinship_packs({}, [{"id": "a", "native_name": {"text": "Kiran", "lang": "pa"}}], ["en"]))
        self.assertIsNone(H.resolve_kinship_packs({}, [{"id": "a", "native_name": "கிரண்"}], ["en"]))

    def test_detected_from_house_type_or_localized_notes(self):
        self.assertIsNone(H.resolve_kinship_packs({}, [{"id": "a", "house_or_patronymic": {"type": "tharavad", "value": "X"}}], ["en"]))
        self.assertIsNone(H.resolve_kinship_packs({}, [{"id": "a", "notes_hi": ["नमस्ते"]}], ["en"]))

    def test_detected_from_south_asia_places(self):
        self.assertIsNone(H.resolve_kinship_packs({}, [{"id": "a", "birthplace": "Amritsar, Punjab, India"}], ["en"]))
        self.assertIsNone(H.resolve_kinship_packs({}, [{"id": "a", "migrations": [{"from": "Lyallpur, British India", "to": "London, UK"}]}], ["en"]))
        self.assertIsNone(H.resolve_kinship_packs({}, [{"id": "a", "birthplace": "New Delhi"}], ["en"]))

    def test_explicit_site_config_always_overrides(self):
        sa_person = [{"id": "a", "birthplace": "Chennai, Tamil Nadu, India"}]
        self.assertEqual(H.resolve_kinship_packs({"kinship_packs": []}, sa_person, ["en", "ta"]), [])
        self.assertEqual(H.resolve_kinship_packs({"kinship_packs": False}, sa_person, ["en", "ta"]), [])
        self.assertEqual(H.resolve_kinship_packs({"kinship_packs": ["hi", "pa"]}, [], ["en"]), ["hi", "pa"])


if __name__ == "__main__":
    unittest.main()
