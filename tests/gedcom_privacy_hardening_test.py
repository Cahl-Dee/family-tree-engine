#!/usr/bin/env python3
"""Comprehensive tests for GEDCOM privacy hardening and fail-closed date parsing.

Covers:
1. GEDCOM RESN (confidential/privacy/locked), Legacy/Ancestris _PRIV/_PRIVATE,
   and Family Historian _FLGS/__PRIVATE/__LIVING flags on import.
2. Scrubbing living AND explicitly-private person names embedded in deceased relatives'
   NAME/GIVN/SURN/AKA fields (lowercase, Title Case, ALL CAPS, parentheticals) on both
   GEDCOM import and export, plus verify_gedcom_privacy leak detection.
3. Fail-closed non-Gregorian & open-ended birth date parsing (Hijri, Persian, French
   Republican, non-ASCII non-Thai digits, AFT/after) while preserving converted Hebrew,
   Japanese Wareki, and Thai Buddhist dates.
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from integrity_html import verify_gedcom_privacy  # noqa: E402
from privacy_rules import (  # noqa: E402
    find_living_name_mentions,
    is_fail_closed_date_ambiguous,
    is_living_privacy,
    scrub_living_names_from_text,
)
import tools.gedcom as gedcom  # noqa: E402


class TestGedcomPrivacyHardening(unittest.TestCase):
    def test_private_flags_legacy_ancestris_family_historian_and_resn(self) -> None:
        """RESN, _PRIV, _PRIVATE, and _FLGS/__PRIVATE/__LIVING must force living/redacted even with old dates or DEAT."""
        ged_content = "\n".join([
            "0 HEAD",
            "1 GEDC",
            "2 VERS 5.5.1",
            "1 CHAR UTF-8",
            "0 @I1@ INDI",
            "1 NAME Arthur /Legacy/",
            "1 BIRT",
            "2 DATE 14 MAY 1890",
            "2 PLAC Springfield, Illinois, United States",
            "1 DEAT",
            "2 DATE 1960",
            "1 _PRIV Y",
            "0 @I2@ INDI",
            "1 NAME Beatrice /Ancestris/",
            "1 BIRT",
            "2 DATE 1885",
            "2 PLAC Lyon, France",
            "1 _PRIVATE",
            "0 @I3@ INDI",
            "1 NAME Charles /FamHist/",
            "1 BIRT",
            "2 DATE 1875",
            "2 PLAC Leeds, Yorkshire, England",
            "1 _FLGS",
            "2 __PRIVATE",
            "0 @I4@ INDI",
            "1 NAME Diana /FamHistLiving/",
            "1 BIRT",
            "2 DATE 1888",
            "1 _FLGS",
            "2 __LIVING",
            "0 @I5@ INDI",
            "1 NAME Edward /ResnLocked/",
            "1 BIRT",
            "2 DATE 1870",
            "1 DEAT Y",
            "1 RESN confidential, locked",
            "0 @I6@ INDI",
            "1 NAME Frank /NotPrivate/",
            "1 BIRT",
            "2 DATE 1870",
            "1 DEAT",
            "2 DATE 1940",
            "1 _PRIV N",
            "0 TRLR",
        ]) + "\n"

        with tempfile.TemporaryDirectory() as td:
            t = pathlib.Path(td)
            ged_p = t / "private_flags.ged"
            out_dir = t / "out"
            ged_p.write_text(ged_content, encoding="utf-8")
            gedcom.import_gedcom(ged_p, out_dir, redact_living_places=True)
            people = {p["name"]: p for p in json.loads((out_dir / "people.json").read_text(encoding="utf-8"))}

            for priv_name in ("Arthur Legacy", "Beatrice Ancestris", "Charles FamHist", "Diana FamHistLiving", "Edward ResnLocked"):
                p = people[priv_name]
                self.assertTrue(p.get("living"), f"{priv_name} should be living=True: {p}")
                self.assertTrue(p.get("private"), f"{priv_name} should be private=True: {p}")
                self.assertNotIn("died", p, f"{priv_name} must not expose died when flagged private")
                self.assertTrue(is_living_privacy(p), f"is_living_privacy must be True for {priv_name}")

            # Verify exact DOB and town were stripped for Arthur Legacy
            self.assertEqual(people["Arthur Legacy"].get("born"), "1890")
            self.assertEqual(people["Arthur Legacy"].get("birthplace"), "Illinois, United States")

            # Explicit _PRIV N with DEAT 1940 remains deceased
            frank = people["Frank NotPrivate"]
            self.assertFalse(frank.get("living"))
            self.assertFalse(frank.get("private", False))
            self.assertEqual(frank.get("died"), "1940")

    def test_living_and_private_names_scrubbed_from_deceased_name_fields(self) -> None:
        """Living AND _PRIV-flagged names embedded in deceased NAME/AKA fields (any casing) must be stripped."""
        ged_content = "\n".join([
            "0 HEAD",
            "1 GEDC",
            "2 VERS 5.5.1",
            "1 CHAR UTF-8",
            "0 @I1@ INDI",
            "1 NAME Alice /Quill/",
            "1 BIRT",
            "2 DATE 1985",
            "0 @I2@ INDI",
            "1 NAME Secret /PrivatePerson/",
            "1 BIRT",
            "2 DATE 1890",
            "1 _PRIV Y",
            "0 @I3@ INDI",
            "1 NAME Mary /Jones/, mother of Alice Quill",
            "1 NAME Mary Jones (wife of Secret PrivatePerson)",
            "2 TYPE aka",
            "1 BIRT",
            "2 DATE 1880",
            "1 DEAT",
            "2 DATE 1950",
            "0 @I4@ INDI",
            "1 NAME Baby Of Alice Quill /Jones/",
            "1 BIRT",
            "2 DATE 1905",
            "1 DEAT",
            "2 DATE 1905",
            "0 @I5@ INDI",
            "1 NAME MARTHA JONES MOTHER OF ALICE QUILL",
            "1 BIRT",
            "2 DATE 1875",
            "1 DEAT",
            "2 DATE 1945",
            "0 @I6@ INDI",
            "1 NAME Alice /Quill/",
            "1 BIRT",
            "2 DATE 1860",
            "1 DEAT",
            "2 DATE 1930",
            "0 TRLR",
        ]) + "\n"

        with tempfile.TemporaryDirectory() as td:
            t = pathlib.Path(td)
            ged_p = t / "embedded_names.ged"
            out_dir = t / "out"
            ged_p.write_text(ged_content, encoding="utf-8")
            gedcom.import_gedcom(ged_p, out_dir, redact_living_places=True)
            people = json.loads((out_dir / "people.json").read_text(encoding="utf-8"))
            by_born = {p.get("born"): p for p in people}

            # 1880 Mary Jones: ", mother of Alice Quill" stripped; AKA "(wife of Secret PrivatePerson)" stripped
            mary = by_born["1880"]
            self.assertNotIn("Alice Quill", mary["name"])
            self.assertEqual(mary["name"], "Mary Jones")
            for ak in mary.get("other_names") or ():
                self.assertNotIn("Secret PrivatePerson", ak["name"])

            # 1905 Title Case: "Baby Of Alice Quill Jones" -> Alice Quill stripped
            baby = by_born["1905"]
            self.assertNotIn("Alice Quill", baby["name"])
            self.assertNotIn("alice quill", baby["name"].lower())

            # 1875 ALL CAPS: "MARTHA JONES MOTHER OF ALICE QUILL" -> ALICE QUILL stripped
            martha = by_born["1875"]
            self.assertNotIn("ALICE QUILL", martha["name"])
            self.assertIn("MARTHA JONES", martha["name"])

            # 1860 deceased Alice Quill sharing a name with living Alice Quill keeps her own name!
            ancestor_alice = by_born["1860"]
            self.assertEqual(ancestor_alice["name"], "Alice Quill")

    def test_gedcom_export_scrubs_and_gate_catches_leaked_living_name(self) -> None:
        """export_gedcom scrubs living names from deceased NAME fields, and verify_gedcom_privacy rejects raw leaks."""
        with tempfile.TemporaryDirectory() as td:
            data_dir = pathlib.Path(td) / "data"
            data_dir.mkdir()
            people = [
                {
                    "id": "liv_alice",
                    "name": "Alice Quill",
                    "gen": 1,
                    "living": True,
                    "born": "1985",
                    "sources": ["s1"],
                },
                {
                    "id": "dec_mary",
                    "name": "Mary Jones, mother of Alice Quill",
                    "gen": 2,
                    "living": False,
                    "born": "1880",
                    "died": "1955",
                    "other_names": [{"name": "Mary Jones (relative of Alice Quill)", "where": "1920 Census"}],
                    "sources": ["s1"],
                },
            ]
            sources = {"s1": {"title": "Public Census"}}
            (data_dir / "people.json").write_text(json.dumps(people), encoding="utf-8")
            (data_dir / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
            (data_dir / "site.json").write_text(json.dumps({"title": "Scrub Test"}), encoding="utf-8")

            ged_text, p_out, s_out, r_out = gedcom.export_gedcom(data_dir, fmt="7.0")
            self.assertNotIn("mother of Alice Quill", ged_text)
            self.assertNotIn("relative of Alice Quill", ged_text)
            self.assertEqual(verify_gedcom_privacy(ged_text, p_out, s_out, r_out), [])

            # Now inject a raw leak into the exported GEDCOM and verify the gate catches it
            leaked_ged = ged_text.replace("1 NAME Mary /Jones/", "1 NAME Mary /Jones/, mother of Alice Quill")
            errs = verify_gedcom_privacy(leaked_ged, p_out, s_out, r_out)
            self.assertTrue(any("NAME leaks living person name" in e for e in errs), errs)

    def test_fail_closed_non_gregorian_and_open_ended_dates(self) -> None:
        """Hijri, Persian, French Republican, Arabic-Indic digits, and AFT dates fail closed to living."""
        ambiguous = [
            "@#DHIJRI@ 1340",
            "12 Ramadan 1345",
            "1340 AH",
            "15 Farvardin 1310",
            "1310 SH",
            "@#DFRENCH R@ 10 Brumaire 12",
            "١٨٩٠",
            "AFT 1880",
            "after 1890",
            "@#DHEBREW@ 15 Tishrei",
        ]
        for dt in ambiguous:
            self.assertTrue(is_fail_closed_date_ambiguous(dt), f"Expected ambiguous: {dt!r}")
            p = {"id": "x", "name": "Test Person", "gen": 6, "born": dt}
            self.assertTrue(is_living_privacy(p), f"Expected fail-closed living for born={dt!r}")

        # Convertible calendars & normal Gregorian pre-cutoff dates remain deceased when gen > 3
        safe_deceased = [
            "1890",
            "14 May 1885",
            "c. 1870",
            "5650",          # Hebrew 5650 -> 1890
            "明治20年",       # Meiji 20 -> 1887
            "พ.ศ. 2435",     # Thai B.E. 2435 -> 1892
        ]
        for dt in safe_deceased:
            self.assertFalse(is_fail_closed_date_ambiguous(dt), f"Should NOT be ambiguous: {dt!r}")
            p = {"id": "x", "name": "Test Person", "gen": 6, "born": dt}
            self.assertFalse(is_living_privacy(p), f"Expected deceased for born={dt!r}")

    def test_scrub_helper_edge_cases(self) -> None:
        self.assertEqual(
            scrub_living_names_from_text("Mary Jones, mother of Alice Quill", ["Alice Quill"]),
            "Mary Jones",
        )
        self.assertEqual(
            scrub_living_names_from_text("Baby Of Alice Quill", ["Alice Quill"]),
            "",
        )
        self.assertEqual(
            scrub_living_names_from_text("Baby Jones, son of Alice Quill", ["Alice Quill"]),
            "Baby Jones",
        )
        self.assertEqual(
            scrub_living_names_from_text("MARTHA JONES (WIFE OF ALICE QUILL)", ["Alice Quill"]),
            "MARTHA JONES",
        )
        self.assertEqual(
            scrub_living_names_from_text("Alice Quill", ["Alice Quill"], own_name="Alice Quill"),
            "Alice Quill",
        )
        self.assertEqual(
            find_living_name_mentions("Mary Jones, mother of Alice Quill", ["Alice Quill"]),
            ["Alice Quill"],
        )


if __name__ == "__main__":
    unittest.main()
