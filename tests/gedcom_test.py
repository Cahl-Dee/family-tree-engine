#!/usr/bin/env python3
"""Unit and round-trip integration tests for tools/gedcom.py (Issue #142)."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from integrity_html import verify_gedcom_privacy, verify_html_and_exports
from privacy_rules import load_site_and_rules
import tools.gedcom as gedcom


def test_format_70_and_551_wrapping_and_escaping() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        data_dir = pathlib.Path(tmp) / "data"
        data_dir.mkdir()
        long_note = (
            "@lead_handle starts line 1 with @middle_tag and continues with multi-byte UTF-8 "
            + ("café naïve Zürich — " * 25)
            + "end.\n@second_line has another @at_sign."
        )
        people = [
            {
                "id": "deceased_note",
                "name": "Clara Vance",
                "gen": 4,
                "sex": "f",
                "born": "1880",
                "died": "1955",
                "birthplace": "Chicago, Illinois, United States",
                "notes": [long_note],
                "sources": ["src_1"],
            }
        ]
        sources = {"src_1": {"title": "Vital Records @Archive"}}
        (data_dir / "people.json").write_text(json.dumps(people), encoding="utf-8")
        (data_dir / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
        (data_dir / "site.json").write_text(json.dumps({"title": "Format Test"}), encoding="utf-8")

        # GEDCOM 7.0: CONT only (never CONC), leading @ -> @@
        ged7, p7, s7, r7 = gedcom.export_gedcom(data_dir, fmt="7.0")
        assert "2 VERS 7.0" in ged7
        assert " CONC " not in ged7, "GEDCOM 7.0 must never emit CONC"
        assert "1 NOTE @@lead_handle" in ged7
        assert "2 CONT @@second_line" in ged7
        assert not verify_gedcom_privacy(ged7, p7, s7, r7)

        # GEDCOM 5.5.1: FORM LINEAGE-LINKED, CHAR UTF-8, CONC <= 240 bytes, all @ -> @@, no leading space on CONC
        ged5, p5, s5, r5 = gedcom.export_gedcom(data_dir, fmt="5.5.1")
        assert "2 VERS 5.5.1" in ged5
        assert "2 FORM LINEAGE-LINKED" in ged5
        assert "1 CHAR UTF-8" in ged5
        assert " CONC " in ged5, "Expected CONC wrapping for >240-byte line in 5.5.1"
        assert " CONT " in ged5
        assert "@@Archive" in ged5
        assert "@@middle_tag" in ged5
        for ln in ged5.splitlines():
            if " CONC " in ln:
                val = ln.split(" CONC ", 1)[1]
                assert not val.startswith(" "), f"CONC chunk starts with leading space: {ln!r}"
                assert len(val.encode("utf-8")) <= 240, f"CONC chunk exceeds 240 bytes: {len(val.encode('utf-8'))}"
        assert not verify_gedcom_privacy(ged5, p5, s5, r5)

        # Round-trip parse of both 7.0 and 5.5.1 recovers exact multiline note
        for raw_ged in (ged7, ged5):
            recs, _ = gedcom.parse_gedcom_tree(raw_ged)
            indi = next(r for r in recs if r["tag"] == "INDI")
            note_val = next(ch["value"] for ch in indi["children"] if ch["tag"] == "NOTE")
            assert note_val == long_note, f"Note round-trip mismatch: {note_val!r} != {long_note!r}"

        # Explicit 7.0 vs 5.5.1 @@ unescaping semantics
        recs_v7, _ = gedcom.parse_gedcom_tree(
            "0 HEAD\n1 GEDC\n2 VERS 7.0\n0 @I1@ INDI\n1 NAME A /B/\n1 NOTE @@lead foo@@bar\n0 TRLR\n"
        )
        assert recs_v7[1]["children"][1]["value"] == "@lead foo@@bar"
        recs_v5, _ = gedcom.parse_gedcom_tree(
            "0 HEAD\n1 GEDC\n2 VERS 5.5.1\n0 @I1@ INDI\n1 NAME A /B/\n1 NOTE @@lead foo@@bar\n0 TRLR\n"
        )
        assert recs_v5[1]["children"][1]["value"] == "@lead foo@bar"


def test_privacy_redaction_and_prewrite_gate() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        data_dir = t / "data"
        data_dir.mkdir()
        people = [
            {
                "id": "kid_secret",
                "name": "Kid Secret",
                "gen": 0,
                "living": True,
                "under13": True,
                "sex": "f",
                "photo": "documents/sample_child_photo.png",
                "parents": [{"id": "mom_lv", "status": "confirmed"}, {"id": "dad_lv", "status": "confirmed"}],
                "sources": ["src_pub", "src_child"],
            },
            {
                "id": "mom_lv",
                "name": "Jane Living",
                "gen": 1,
                "sex": "f",
                "living": True,
                "born": "14 May 1982",
                "birthplace": "Austin, Texas, United States",
                "spouses": [{"id": "dad_lv", "status": "confirmed"}],
                "careers": [
                    {
                        "role": "Architect",
                        "org": "Studio",
                        "years": "2012–present",
                        "place": "Austin, Texas, United States",
                        "source": "src_pub",
                        "confidence": "confirmed",
                    },
                    {
                        "role": "Planner in Round Rock",
                        "years": "2010",
                        "place": "Texas, United States",
                        "source": "src_pub",
                        "confidence": "confirmed",
                    },
                ],
                "ev": [{"type": "Residence", "date": "2015", "place": "Round Rock, Texas, United States"}],
                "notes": ["Lives at 123 Main St, Austin, TX 78701, jane@example.com, 512-555-0199."],
                "sources": ["src_pub", "own_private_note"],
            },
            {
                "id": "dad_lv",
                "name": "John Living",
                "gen": 1,
                "sex": "m",
                "living": True,
                "born": "1980",
                "birthplace": "Chicago, Illinois, United States",
                "spouses": [{"id": "mom_lv", "status": "confirmed"}],
                "sources": ["src_pub"],
            },
            {
                "id": "gramps_dec",
                "name": "Grandpa Dead",
                "gen": 2,
                "sex": "m",
                "born": "1910",
                "died": "1985",
                "birthplace": "Chicago, Illinois, United States",
                "notes": [
                    "Visited Jane born 14 May 1982, also May 14, 1982, 1982-05-14, 05/14/1982, and 14 de mayo de 1982."
                ],
                "sources": ["src_pub"],
            },
        ]
        sources = {
            "src_pub": {"title": "Public family record 14 May 1982 Austin, TX"},
            "src_child": {"title": "Child photo", "url": "documents/sample_child_photo.png", "shows_child": True},
            "own_private_note": {"title": "Private email", "local_file": "private_archive/secret.pdf"},
        }
        (data_dir / "people.json").write_text(json.dumps(people), encoding="utf-8")
        (data_dir / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
        (data_dir / "site.json").write_text(json.dumps({"title": "Privacy Test"}), encoding="utf-8")

        # Default export keeps under-13 as NAME + FAMC only
        ged_def, p, s, r = gedcom.export_gedcom(data_dir, fmt="7.0", omit_under13=False)
        assert not verify_gedcom_privacy(ged_def, p, s, r)
        assert "Kid /Secret/" in ged_def
        assert "kid_secret" not in ged_def
        assert "sample_child_photo.png" not in ged_def
        assert "private_archive" not in ged_def
        assert "own_private_note" not in ged_def
        assert "14 MAY 1982" not in ged_def
        assert "14 May 1982" not in ged_def
        assert "May 14, 1982" not in ged_def
        assert "1982-05-14" not in ged_def
        assert "05/14/1982" not in ged_def
        assert "14 de mayo de 1982" not in ged_def
        assert "Austin" not in ged_def
        assert "Round Rock" not in ged_def
        assert "jane@example.com" not in ged_def
        assert "512-555-0199" not in ged_def
        assert "2 DATE 1982" in ged_def
        assert "2 PLAC Texas, United States" in ged_def

        # --omit-under13 excludes under-13 completely
        ged_omit, _, _, _ = gedcom.export_gedcom(data_dir, fmt="7.0", omit_under13=True)
        assert "Kid /Secret/" not in ged_omit
        assert not verify_gedcom_privacy(ged_omit, p, s, r)

        # Pre-write gate refuses to write output file on leak
        out_ged = t / "should_not_exist.ged"
        orig_export = gedcom.export_gedcom
        try:
            def _leaky_export(*args, **kwargs):
                return (
                    "0 HEAD\n1 GEDC\n2 VERS 7.0\n0 @I1@ INDI\n1 NAME Jane /Living/\n1 BIRT\n2 DATE 14 MAY 1982\n2 PLAC Austin, Texas, United States\n0 TRLR\n",
                    people,
                    sources,
                    {},
                )
            gedcom.export_gedcom = _leaky_export
            rc = gedcom.main(["export", "--data", str(data_dir), "--out", str(out_ged)])
            assert rc != 0, "Expected non-zero exit when verify_gedcom_privacy fails"
            assert not out_ged.exists(), "Pre-write gate must NOT write leaked GEDCOM file"
        finally:
            gedcom.export_gedcom = orig_export


def test_import_encodings_ansel_cont_conc_notes_and_custom_tags() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)

        # 1. ANSEL with pre-base combining diacritics & special characters
        ansel_bytes = (
            b"0 HEAD\r\n1 GEDC\r\n2 VERS 5.5.1\r\n1 CHAR ANSEL\r\n"
            b"0 @I1@ INDI\r\n1 NAME Jos\xe2e /M\xe8uller/\r\n1 SEX M\r\n"
            b"1 BIRT\r\n2 DATE 1890\r\n2 PLAC Munich, Bavaria, Germany\r\n"
            b"1 DEAT\r\n2 DATE 1960\r\n"
            b"1 _UID ABC123\r\n1 _FSFTID KWXX-111\r\n"
            b"1 NOTE @N1@\r\n"
            b"0 @N1@ NOTE Line one with @@at and \r\n1 CONC continued text\r\n1 CONT second \xe4n line \xb1\r\n"
            b"0 TRLR\r\n"
        )
        ansel_ged = t / "ansel.ged"
        ansel_ged.write_bytes(ansel_bytes)
        out_ansel = t / "out_ansel"
        summary = gedcom.import_gedcom(ansel_ged, out_ansel)
        assert summary["encoding"] == "ansel"
        assert summary["custom_tags"] == {"_FSFTID": 1, "_UID": 1}
        people_a = json.loads((out_ansel / "people.json").read_text(encoding="utf-8"))
        assert people_a[0]["name"] == "José Müller", people_a[0]["name"]
        assert people_a[0]["notes"] == ["Line one with @at and continued text\nsecond ñ line ł"], people_a[0]["notes"]

        # 2. UTF-16 with BOM + cp1252 (ANSI) + UTF-8-SIG + Latin-1 + ASCII
        utf16_text = (
            "0 HEAD\n1 GEDC\n2 VERS 5.5.1\n1 CHAR UNICODE\n"
            "0 @I1@ INDI\n1 NAME Lucía /Vega/\n1 SEX F\n1 BIRT\n2 DATE 1900\n2 PLAC Madrid, Spain\n1 DEAT\n2 DATE 1975\n0 TRLR\n"
        )
        (t / "utf16.ged").write_bytes(utf16_text.encode("utf-16"))
        s16 = gedcom.import_gedcom(t / "utf16.ged", t / "out_utf16")
        assert s16["encoding"] == "utf-16"
        assert json.loads((t / "out_utf16" / "people.json").read_text(encoding="utf-8"))[0]["name"] == "Lucía Vega"

        cp1252_text = (
            "0 HEAD\n1 GEDC\n2 VERS 5.5.1\n1 CHAR ANSI\n"
            "0 @I1@ INDI\n1 NAME François /René/\n1 SEX M\n1 BIRT\n2 DATE 1895\n2 PLAC Paris, France\n"
            "1 NOTE \u201cQuoted note\u201d\n1 DEAT\n2 DATE 1965\n0 TRLR\n"
        )
        (t / "ansi.ged").write_bytes(cp1252_text.encode("cp1252"))
        s_ansi = gedcom.import_gedcom(t / "ansi.ged", t / "out_ansi")
        assert s_ansi["encoding"] == "cp1252"
        p_ansi = json.loads((t / "out_ansi" / "people.json").read_text(encoding="utf-8"))
        assert "“Quoted note”" in p_ansi[0]["notes"]

        utf8_bom = "\ufeff0 HEAD\n1 CHAR UTF-8\n0 @I1@ INDI\n1 NAME Ada /Lovelace/\n1 BIRT\n2 DATE 1815\n1 DEAT\n2 DATE 1852\n0 TRLR\n"
        (t / "bom.ged").write_bytes(utf8_bom.encode("utf-8"))
        assert gedcom.import_gedcom(t / "bom.ged", t / "out_bom")["encoding"] == "utf-8-sig"

        latin1_text = "0 HEAD\n1 CHAR LATIN1\n0 @I1@ INDI\n1 NAME Hans /Groß/\n1 BIRT\n2 DATE 1880\n1 DEAT\n2 DATE 1940\n0 TRLR\n"
        (t / "lat1.ged").write_bytes(latin1_text.encode("latin-1"))
        assert gedcom.import_gedcom(t / "lat1.ged", t / "out_lat1")["encoding"] == "latin-1"

        ascii_text = "0 HEAD\n1 CHAR ASCII\n0 @I1@ INDI\n1 NAME John /Doe/\n1 BIRT\n2 DATE 1870\n1 DEAT\n2 DATE 1930\n0 TRLR\n"
        (t / "asc.ged").write_bytes(ascii_text.encode("ascii"))
        assert gedcom.import_gedcom(t / "asc.ged", t / "out_asc")["encoding"] == "ascii"

        # --overwrite guard
        try:
            gedcom.import_gedcom(t / "asc.ged", t / "out_asc", overwrite=False)
            assert False, "Expected FileExistsError without --overwrite"
        except FileExistsError:
            pass
        gedcom.import_gedcom(t / "asc.ged", t / "out_asc", overwrite=True)


def test_full_roundtrip_import_check_build_export() -> None:
    fixture_ged = "\n".join([
        "0 HEAD",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
        "1 SOUR SyntheticGen",
        "2 NAME Synthetic Roundtrip Family",
        "0 @S1@ SOUR",
        "1 TITL Bavarian Civil Register (1948)",
        "1 WWW https://example.org/parish",
        "0 @S2@ SOUR",
        "1 TITL Illinois Directory (1985)",
        "0 @I1@ INDI",
        "1 NAME Heinrich /Bauer/",
        "1 SEX M",
        "1 BIRT",
        "2 DATE ABT 1945",
        "2 PLAC Munich, Bavaria, Germany",
        "1 DEAT",
        "2 DATE 2005",
        "2 PLAC Chicago, Illinois, United States",
        "1 OCCU Master Baker — Bauer Bakery",
        "2 DATE BET 1970 AND 2002",
        "2 PLAC Chicago, Illinois, United States",
        "2 SOUR @S1@",
        "3 QUAY 3",
        "1 FAMS @F1@",
        "1 SOUR @S1@",
        "0 @I2@ INDI",
        "1 NAME Maria /Weber/",
        "1 NAME Mary /Bauer/",
        "2 TYPE aka",
        "2 NOTE 1972 Marriage Record",
        "1 SEX F",
        "1 BIRT",
        "2 DATE 14 MAY 1948",
        "2 PLAC Naples, Campania, Italy",
        "1 DEAT",
        "2 DATE 2012",
        "2 PLAC Chicago, Illinois, United States",
        "1 FAMS @F1@",
        "1 SOUR @S1@",
        "0 @I3@ INDI",
        "1 NAME Paul /Bauer/",
        "1 SEX M",
        "1 BIRT",
        "2 DATE 12 JUN 1978",
        "2 PLAC Chicago, Illinois, United States",
        "1 OCCU Software Engineer — Civic Lab",
        "2 DATE 2005",
        "2 PLAC Chicago, Illinois, United States",
        "2 SOUR @S2@",
        "3 QUAY 3",
        "1 EDUC State University — Engineering",
        "2 DATE 2000",
        "2 PLAC Chicago, Illinois, United States",
        "2 SOUR @S2@",
        "3 QUAY 3",
        "1 NOTE Call 312-555-0199 or paul@example.com.",
        "1 FAMC @F1@",
        "1 FAMS @F2@",
        "1 SOUR @S2@",
        "0 @I4@ INDI",
        "1 NAME Clara /Ortiz/",
        "1 SEX F",
        "1 BIRT",
        "2 DATE 20 AUG 1981",
        "2 PLAC Austin, Texas, United States",
        "1 FAMC @F_UNK@",
        "1 FAMS @F2@",
        "1 SOUR @S2@",
        "0 @I5@ INDI",
        "1 NAME Leo /Bauer/",
        "1 SEX M",
        "1 BIRT",
        "2 DATE 5 MAR 2018",
        "2 PLAC Chicago, Illinois, United States",
        "1 FAMC @F2@",
        "0 @F1@ FAM",
        "1 HUSB @I1@",
        "1 WIFE @I2@",
        "1 CHIL @I3@",
        "1 MARR",
        "2 DATE 1972",
        "2 PLAC Chicago, Illinois, United States",
        "0 @F2@ FAM",
        "1 HUSB @I3@",
        "1 WIFE @I4@",
        "1 CHIL @I5@",
        "0 TRLR",
    ]) + "\n"

    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        in_ged = t / "input.ged"
        in_ged.write_text(fixture_ged, encoding="utf-8")
        tree_dir = t / "tree"
        out_html = t / "out_html"

        summary = gedcom.import_gedcom(in_ged, tree_dir, redact_living_places=True)
        assert summary["people_count"] == 5
        assert summary["deceased_count"] == 2
        assert summary["living_count"] == 2
        assert summary["under13_count"] == 1
        assert summary["living_dob_trimmed"] == 2
        assert summary["geo_gaps"] == [], summary["geo_gaps"]
        assert summary["bio_errors"] == [], summary["bio_errors"]
        assert summary["bio_warnings"] == [], summary["bio_warnings"]

        people = json.loads((tree_dir / "people.json").read_text(encoding="utf-8"))
        by_id = {p["id"]: p for p in people}
        assert by_id["paul_bauer"]["born"] == "1978"
        assert by_id["paul_bauer"]["birthplace"] == "Illinois, United States"
        assert by_id["paul_bauer"]["careers"][0]["place"] == "Illinois, United States"
        assert by_id["paul_bauer"]["education"][0]["place"] == "Illinois, United States"
        assert "notes" not in by_id["paul_bauer"]  # PII note stripped
        assert by_id["leo_bauer"]["under13"] is True
        for forb in ("born", "birthplace", "died", "buried", "careers", "education", "news", "migrations", "sex"):
            assert forb not in by_id["leo_bauer"], f"Under-13 has forbidden field {forb}"

        # check_integrity.py + build.py + explorer.py + verify_html_and_exports
        subprocess.run([sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(tree_dir)], check=True)
        subprocess.run([sys.executable, str(ENGINE_ROOT / "build.py"), "--data", str(tree_dir), "--out", str(out_html)], check=True)
        subprocess.run([sys.executable, str(ENGINE_ROOT / "explorer.py"), "--data", str(tree_dir), "--out", str(out_html)], check=True)

        # Export 7.0 & 5.5.1 and verify via both verify_gedcom_privacy and verify_html_and_exports
        out_7 = out_html / "roundtrip_7.ged"
        out_5 = out_html / "roundtrip_551.ged"
        assert gedcom.main(["export", "--data", str(tree_dir), "--out", str(out_7), "--format", "7.0"]) == 0
        assert gedcom.main(["export", "--data", str(tree_dir), "--out", str(out_5), "--format", "5.5.1"]) == 0

        errs, targets = verify_html_and_exports(tree_dir, exports_dir=out_html, gedcom_paths=[out_7, out_5])
        assert not errs, f"Roundtrip failed verify_html_and_exports: {errs}"
        assert len(targets) >= 4

        # Re-import exported 7.0 and confirm person/family structure survives
        re_dir = t / "reimport"
        re_sum = gedcom.import_gedcom(out_7, re_dir)
        assert re_sum["people_count"] == 5
        assert re_sum["under13_count"] == 1
        assert re_sum["living_count"] == 2
        assert re_sum["deceased_count"] == 2
        subprocess.run([sys.executable, str(ENGINE_ROOT / "check_integrity.py"), "--data", str(re_dir)], check=True)


def test_demo_export_both_formats() -> None:
    demo = ENGINE_ROOT / "demo"
    _, rules = load_site_and_rules(demo)
    people = json.loads((demo / "people.json").read_text(encoding="utf-8"))
    sources = json.loads((demo / "sources.json").read_text(encoding="utf-8"))
    for fmt in ("7.0", "5.5.1"):
        ged_text, _, _, _ = gedcom.export_gedcom(demo, fmt=fmt)
        errs = verify_gedcom_privacy(ged_text, people, sources, rules, label=f"demo_{fmt}.ged")
        assert not errs, f"Demo {fmt} export failed privacy gate: {errs}"


def main() -> None:
    test_format_70_and_551_wrapping_and_escaping()
    test_privacy_redaction_and_prewrite_gate()
    test_import_encodings_ansel_cont_conc_notes_and_custom_tags()
    test_full_roundtrip_import_check_build_export()
    test_demo_export_both_formats()
    print("gedcom_test.py: ALL PASSED")


if __name__ == "__main__":
    main()
