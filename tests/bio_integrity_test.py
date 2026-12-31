#!/usr/bin/env python3
"""Unit and safety tests for integrity_bio.py (Issue #141)."""
from __future__ import annotations

import datetime
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from integrity_bio import ParsedDate, check_bio_and_chronology, parse_genealogy_date
import research_index as ri


def test_parse_genealogy_dates() -> None:
    d = parse_genealogy_date("14 May 1948")
    assert d == ParsedDate(datetime.date(1948, 5, 14), datetime.date(1948, 5, 14), "day", False), d
    assert parse_genealogy_date("May 14, 1948") == d
    assert parse_genealogy_date("1948-05-14") == d

    m = parse_genealogy_date("Feb 1939")
    assert m == ParsedDate(datetime.date(1939, 2, 1), datetime.date(1939, 2, 28), "month", False), m
    assert parse_genealogy_date("February 1939") == m
    assert parse_genealogy_date("1939-02") == m
    # Leap year February
    ml = parse_genealogy_date("Feb 1940")
    assert ml == ParsedDate(datetime.date(1940, 2, 1), datetime.date(1940, 2, 29), "month", False), ml

    y = parse_genealogy_date("1948")
    assert y == ParsedDate(datetime.date(1948, 1, 1), datetime.date(1948, 12, 31), "year", False), y

    for approx_str in ("c. 1890", "ca. 1890", "circa 1890", "abt. 1890", "about 1890", "~1890", "bapt. 1890"):
        ap = parse_genealogy_date(approx_str)
        assert ap == ParsedDate(datetime.date(1885, 1, 1), datetime.date(1895, 12, 31), "year", True), (approx_str, ap)

    dec = parse_genealogy_date("1880s")
    assert dec == ParsedDate(datetime.date(1880, 1, 1), datetime.date(1889, 12, 31), "decade", False), dec

    for rng_str in ("1880–1885", "1880-1885", "between 1880 and 1885", "bet. 1880 and 1885"):
        rg = parse_genealogy_date(rng_str)
        assert rg == ParsedDate(datetime.date(1880, 1, 1), datetime.date(1885, 12, 31), "range", False), (rng_str, rg)

    b1 = parse_genealogy_date("before 1920")
    assert b1 == ParsedDate(None, datetime.date(1920, 12, 31), "bounded", False), b1
    assert parse_genealogy_date("bef. 1920") == b1
    b2 = parse_genealogy_date("bef 14 May 1920")
    assert b2 == ParsedDate(None, datetime.date(1920, 5, 14), "bounded", False), b2

    a1 = parse_genealogy_date("after Feb 1939")
    assert a1 == ParsedDate(datetime.date(1939, 2, 1), None, "bounded", False), a1
    a2 = parse_genealogy_date("aft. 1939")
    assert a2 == ParsedDate(datetime.date(1939, 1, 1), None, "bounded", False), a2
    assert parse_genealogy_date("from 1939") == a2

    for empty in (None, "", "   ", "living", "?", "unknown"):
        assert parse_genealogy_date(empty) is None, empty

    for bad in ("31 Feb 1900", "29 Feb 1901", "1900-13-01", "1890-1880", "not a date"):
        assert parse_genealogy_date(bad) is None, bad


def test_invalid_dates_emit_warnings() -> None:
    people = [
        {
            "id": "p_bad_dates",
            "name": "Bad Dates",
            "gen": 2,
            "born": "31 Feb 1900",
            "died": "29 Feb 1901",
            "ev": [{"type": "Marriage", "date": "1925-13-01"}],
            "spouses": [{"id": "p_ok", "status": "confirmed", "date": "gibberish"}],
        },
        {
            "id": "p_ok",
            "name": "Ok Spouse",
            "gen": 2,
            "born": "unknown",
            "died": "?",
            "spouses": [{"id": "p_bad_dates", "status": "confirmed"}],
        },
    ]
    errs, warns, infos = check_bio_and_chronology(people)
    assert errs == [], errs
    assert infos == [], infos
    assert len(warns) == 4, warns


def test_death_before_birth_and_lifespan() -> None:
    people = [
        {"id": "dead_early", "name": "Dead Early", "gen": 2, "born": "1920", "died": "1919"},
        {"id": "approx_ok", "name": "Approx Ok", "gen": 2, "born": "c. 1920", "died": "1916"},
        {"id": "age_105_ok", "name": "Age 105", "gen": 2, "born": "1800", "died": "1906"},
        {"id": "age_106_warn", "name": "Age 106", "gen": 2, "born": "1800", "died": "1907"},
        {"id": "age_111_err", "name": "Age 111", "gen": 2, "born": "1800", "died": "1912"},
        {"id": "stale_living", "name": "Stale Living", "gen": 2, "born": "1890", "living": True},
        {"id": "hist_no_died", "name": "Historical Undated Death", "gen": 4, "born": "1800"},
    ]
    errs, warns, _ = check_bio_and_chronology(people)
    assert any("dead_early" in e and "death_before_birth" in e for e in errs), errs
    assert not any("approx_ok" in m for m in errs + warns), (errs, warns)
    assert not any("age_105_ok" in m for m in errs + warns), (errs, warns)
    assert any("age_106_warn" in w and "lifespan" in w for w in warns), warns
    assert any("age_111_err" in e and "lifespan" in e for e in errs), errs
    assert any("stale_living" in w and "lifespan" in w for w in warns), warns
    assert not any("hist_no_died" in m for m in errs + warns), (errs, warns)


def test_posthumous_and_leap_year() -> None:
    people = [
        {"id": "mom", "name": "Mom", "gen": 3, "sex": "f", "born": "1890", "died": "10 May 1920"},
        {"id": "after_mom", "name": "After Mom", "gen": 2, "born": "11 May 1920", "parents": [{"id": "mom", "status": "confirmed"}]},
        {"id": "dad_coarse", "name": "Dad Coarse", "gen": 3, "sex": "m", "born": "1890", "died": "1920"},
        {"id": "within_1y_coarse", "name": "Within 1y Coarse", "gen": 2, "born": "1921", "parents": [{"id": "dad_coarse", "status": "confirmed"}]},
        {"id": "over_1y_coarse", "name": "Over 1y Coarse", "gen": 2, "born": "1922", "parents": [{"id": "dad_coarse", "status": "confirmed"}]},
        {"id": "dad_leap", "name": "Dad Leap", "gen": 3, "sex": "m", "born": "1890", "died": "29 Feb 1920"},
        {"id": "leap_ok", "name": "Leap Ok", "gen": 2, "born": "28 Feb 1921", "parents": [{"id": "dad_leap", "status": "confirmed"}]},
        {"id": "leap_bad", "name": "Leap Bad", "gen": 2, "born": "1 Mar 1921", "parents": [{"id": "dad_leap", "status": "confirmed"}]},
    ]
    errs, warns, _ = check_bio_and_chronology(people)
    assert any("after_mom" in e and "posthumous" in e for e in errs), errs
    assert not any("within_1y_coarse" in m for m in errs + warns), (errs, warns)
    assert any("over_1y_coarse" in e and "posthumous" in e for e in errs), errs
    assert not any("leap_ok" in m for m in errs + warns), (errs, warns)
    assert any("leap_bad" in e and "posthumous" in e for e in errs), errs


def test_parent_age_thresholds() -> None:
    people = [
        {"id": "m_young_err", "name": "Young Err", "gen": 2, "sex": "f", "born": "1910"},
        {"id": "m_young_warn", "name": "Young Warn", "gen": 2, "sex": "f", "born": "1908"},
        {"id": "m_old_warn", "name": "Old Warn", "gen": 2, "sex": "f", "born": "1870"},
        {"id": "m_old_err", "name": "Old Err", "gen": 2, "sex": "f", "born": "1860"},
        {"id": "f_old_warn", "name": "Dad Old", "gen": 2, "sex": "m", "born": "1835"},
        {"id": "c_young_err", "name": "Child 1", "gen": 1, "born": "1923", "parents": [{"id": "m_young_err", "status": "confirmed"}]},
        {"id": "c_young_warn", "name": "Child 2", "gen": 1, "born": "1923", "parents": [{"id": "m_young_warn", "status": "confirmed"}]},
        {"id": "c_old_warn", "name": "Child 3", "gen": 1, "born": "1923", "parents": [{"id": "m_old_warn", "status": "confirmed"}]},
        {"id": "c_old_err", "name": "Child 4", "gen": 1, "born": "1923", "parents": [{"id": "m_old_err", "status": "confirmed"}]},
        {"id": "c_dad_old", "name": "Child 5", "gen": 1, "born": "1923", "parents": [{"id": "f_old_warn", "status": "confirmed"}]},
    ]
    errs, warns, _ = check_bio_and_chronology(people)
    assert any("m_young_err" in e and "parent_age" in e for e in errs), errs
    assert any("m_young_warn" in w and "parent_age" in w for w in warns), warns
    assert any("m_old_warn" in w and "parent_age" in w for w in warns), warns
    assert any("m_old_err" in e and "parent_age" in e for e in errs), errs
    assert any("f_old_warn" in w and "parent_age" in w for w in warns), warns
    assert not any("f_old_warn" in e for e in errs), errs


def test_marriage_dates_and_spouse_checks() -> None:
    people = [
        {
            "id": "groom",
            "name": "Groom",
            "gen": 2,
            "born": "1900",
            "died": "1940",
            "spouses": [{"id": "bride", "status": "confirmed"}],
            "ev": [{"type": "Marriage", "date": "1945"}],
        },
        {
            "id": "bride",
            "name": "Bride",
            "gen": 2,
            "born": "1935",
            "died": "1990",
            "spouses": [{"id": "groom", "status": "confirmed"}],
        },
        {
            "id": "early_p",
            "name": "Early Spouse",
            "gen": 2,
            "born": "1920",
            "spouses": [{"id": "partner_b", "status": "confirmed", "date": "1915"}],
        },
        {
            "id": "partner_b",
            "name": "Partner B",
            "gen": 2,
            "born": "1900",
            "spouses": [{"id": "early_p", "status": "confirmed"}],
        },
    ]
    errs, warns, _ = check_bio_and_chronology(people)
    assert any("groom" in e and "after death" in e for e in errs), errs
    assert any("bride" in w and "under age 14" in w for w in warns), warns
    assert any("early_p" in e and "earlier than birth" in e for e in errs), errs

    # Widow with 1 in-tree spouse and 2 Marriage events (remarriage after first husband's death)
    # must not attribute the second marriage date to the deceased first husband.
    remarriage_people = [
        {
            "id": "first_husband",
            "name": "First Husband",
            "gen": 2,
            "born": "1834",
            "died": "7 October 1861",
            "spouses": [{"id": "widow", "status": "confirmed"}],
            "ev": [{"type": "Marriage", "date": "10 Jun 1860"}],
        },
        {
            "id": "widow",
            "name": "Widow",
            "gen": 2,
            "born": "20 November 1844",
            "spouses": [{"id": "first_husband", "status": "confirmed"}],
            "ev": [
                {"type": "Marriage", "date": "10 Jun 1860"},
                {"type": "Marriage", "date": "23 Aug 1862"},
            ],
        },
    ]
    r_errs, r_warns, _ = check_bio_and_chronology(remarriage_people)
    assert r_errs == [], r_errs
    assert r_warns == [], r_warns


def test_allowlists() -> None:
    people = [
        {
            "id": "centenarian",
            "name": "Confirmed Centenarian",
            "gen": 3,
            "born": "1880",
            "died": "1995",
            "bio_allow": ["lifespan"],
        },
        {
            "id": "rule_exempt",
            "name": "Rule Exempt",
            "gen": 3,
            "born": "1880",
            "died": "1995",
        },
    ]
    rules = {"bio_allowlist": {"rule_exempt": ["all"]}}
    errs, warns, infos = check_bio_and_chronology(people, rules=rules)
    assert errs == [] and warns == [] and infos == [], (errs, warns, infos)


def test_cycle_detection_and_pedigree_collapse() -> None:
    # Pedigree collapse diamond: first-cousin marriage (R -> P1 -> U1 -> GF/GM; R -> P2 -> U2 -> GF/GM)
    diamond_people = [
        {"id": "gf", "name": "Grandfather", "gen": 3, "sex": "m", "born": "1850", "died": "1920"},
        {"id": "gm", "name": "Grandmother", "gen": 3, "sex": "f", "born": "1855", "died": "1925"},
        {"id": "u1", "name": "Uncle One", "gen": 2, "sex": "m", "born": "1880", "died": "1950", "parents": [{"id": "gf", "status": "confirmed"}, {"id": "gm", "status": "confirmed"}]},
        {"id": "u2", "name": "Aunt Two", "gen": 2, "sex": "f", "born": "1883", "died": "1955", "parents": [{"id": "gf", "status": "confirmed"}, {"id": "gm", "status": "confirmed"}]},
        {"id": "p1", "name": "Cousin Father", "gen": 1, "sex": "m", "born": "1910", "died": "1980", "parents": [{"id": "u1", "status": "confirmed"}]},
        {"id": "p2", "name": "Cousin Mother", "gen": 1, "sex": "f", "born": "1912", "died": "1985", "parents": [{"id": "u2", "status": "confirmed"}]},
        {"id": "r", "name": "Root Child", "gen": 0, "born": "1940", "died": "2010", "parents": [{"id": "p1", "status": "confirmed"}, {"id": "p2", "status": "confirmed"}]},
    ]
    errs, warns, infos = check_bio_and_chronology(diamond_people, site={"root_ids": ["r"]})
    assert errs == [], errs
    assert warns == [], warns
    assert len(infos) == 2, infos
    assert any("[INFO] Pedigree collapse: Grandfather (gf) appears on 2 paths in Root Child's ancestor DAG" == m for m in infos), infos
    assert any("[INFO] Pedigree collapse: Grandmother (gm) appears on 2 paths in Root Child's ancestor DAG" == m for m in infos), infos

    # Cycle in parent graph: error reported, terminates cleanly
    cycle_people = [
        {"id": "a", "name": "Node A", "gen": 0, "parents": [{"id": "b", "status": "confirmed"}]},
        {"id": "b", "name": "Node B", "gen": 1, "parents": [{"id": "c", "status": "confirmed"}]},
        {"id": "c", "name": "Node C", "gen": 2, "parents": [{"id": "a", "status": "confirmed"}]},
    ]
    c_errs, c_warns, _ = check_bio_and_chronology(cycle_people, site={"root_ids": ["a"]})
    assert any("Cycle in parent graph" in e for e in c_errs), c_errs
    assert c_warns == [], c_warns


def test_codebase_traversal_safety_audit() -> None:
    """Verify build.py, explorer.py, research_index.py, and web/js terminate cleanly on pedigree collapse & cycles."""
    sources = {"src_test": {"title": "Test Source"}}

    # 1. Pedigree collapse diamond + 2. Accidental cycle
    for label, parents_patch in (
        ("diamond", {}),
        ("cycle", {"gf": [{"id": "r", "status": "confirmed"}]}),
    ):
        people = [
            {"id": "r", "name": "Root Child", "gen": 0, "born": "1940", "died": "2010", "birthplace": "Chicago, Illinois, United States", "parents": [{"id": "p1", "status": "confirmed"}, {"id": "p2", "status": "confirmed"}], "sources": ["src_test"]},
            {"id": "p1", "name": "Parent One", "gen": 1, "born": "1910", "died": "1980", "birthplace": "Chicago, Illinois, United States", "parents": [{"id": "u1", "status": "confirmed"}], "sources": ["src_test"]},
            {"id": "p2", "name": "Parent Two", "gen": 1, "born": "1912", "died": "1985", "birthplace": "Chicago, Illinois, United States", "parents": [{"id": "u2", "status": "confirmed"}], "sources": ["src_test"]},
            {"id": "u1", "name": "Uncle One", "gen": 2, "born": "1880", "died": "1950", "birthplace": "Chicago, Illinois, United States", "parents": [{"id": "gf", "status": "confirmed"}], "sources": ["src_test"]},
            {"id": "u2", "name": "Aunt Two", "gen": 2, "born": "1883", "died": "1955", "birthplace": "Chicago, Illinois, United States", "parents": [{"id": "gf", "status": "confirmed"}], "sources": ["src_test"]},
            {"id": "gf", "name": "Grandfather", "gen": 3, "born": "1850", "died": "1920", "birthplace": "Chicago, Illinois, United States", "parents": parents_patch.get("gf", []), "sources": ["src_test"]},
        ]
        # research_index.compute_lineages
        direct, _ = ri.compute_lineages(people)
        assert "gf" in direct, (label, direct)

        with tempfile.TemporaryDirectory() as tmp:
            td = pathlib.Path(tmp)
            out = td / "out"
            (td / "people.json").write_text(json.dumps(people), encoding="utf-8")
            (td / "sources.json").write_text(json.dumps(sources), encoding="utf-8")
            (td / "site.json").write_text(json.dumps({"title": "Test", "root_ids": ["r"]}), encoding="utf-8")
            shutil.copy2(ENGINE_ROOT / "map_outlines.json", td / "map_outlines.json")
            for script in ("build.py", "explorer.py"):
                proc = subprocess.run(
                    [sys.executable, str(ENGINE_ROOT / script), "--data", str(td), "--out", str(out)],
                    cwd=ENGINE_ROOT,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                assert proc.returncode == 0, f"{script} failed on {label}: {proc.stderr}\n{proc.stdout}"
            assert (out / "explorer.html").is_file()
            assert (out / "index.html").is_file()

    # 3. Verify web/js/01_core.js graph helpers (up, path, connectPath, allPaths) terminate on diamond + cycle
    core_js = (ENGINE_ROOT / "web" / "js" / "01_core.js").read_text(encoding="utf-8")
    # Extract helper block from `function up(` through `allPaths` end
    m_up = core_js.index("function up(")
    m_end = core_js.index("function locTxt(")
    js_snippet = core_js[m_up:m_end]
    node_probe = """
const lang = 'en', ROOT = 'r', PARTNER = null;
const N = {
  r:  {n:'Root',pa:[['p1','confirmed'],['p2','confirmed']],sp:[],sb:[]},
  p1: {n:'P1',pa:[['u1','confirmed']],sp:[],sb:[]},
  p2: {n:'P2',pa:[['u2','confirmed']],sp:[],sb:[]},
  u1: {n:'U1',pa:[['gf','confirmed']],sp:[],sb:[]},
  u2: {n:'U2',pa:[['gf','confirmed']],sp:[],sb:[]},
  gf: {n:'GF',pa:[['r','confirmed']],sp:[],sb:[]},
};
const kids = {};
for (const i of Object.keys(N)) for (const [p, st] of N[i].pa) (kids[p] = kids[p] || []).push([i, st]);
const first = i => N[i].n;
const dispName = i => N[i].n;
const shortName = i => N[i].n;
const tr = (en) => en;
""" + js_snippet + """
const u = up('r');
if (u.size !== 6) throw new Error('unexpected up size: ' + u.size);
const ps = allPaths('gf', 'r', 20);
if (ps.length !== 2) throw new Error('unexpected allPaths len: ' + ps.length);
const cp = connectPath('gf', 'r');
if (!cp || !cp.length) throw new Error('missing connectPath');
"""
    proc_js = subprocess.run(["node", "-e", node_probe], capture_output=True, text=True, timeout=5)
    assert proc_js.returncode == 0, f"JS traversal probe failed: {proc_js.stderr}"


def test_demo_clean() -> None:
    demo = ENGINE_ROOT / "demo"
    people = json.loads((demo / "people.json").read_text(encoding="utf-8"))
    site = json.loads((demo / "site.json").read_text(encoding="utf-8"))
    rules = json.loads((demo / "site_rules.json").read_text(encoding="utf-8"))
    errs, warns, infos = check_bio_and_chronology(people, site, rules)
    assert errs == [], errs
    assert warns == [], warns
    assert infos == [], infos


if __name__ == "__main__":
    test_parse_genealogy_dates()
    test_invalid_dates_emit_warnings()
    test_death_before_birth_and_lifespan()
    test_posthumous_and_leap_year()
    test_parent_age_thresholds()
    test_marriage_dates_and_spouse_checks()
    test_allowlists()
    test_cycle_detection_and_pedigree_collapse()
    test_codebase_traversal_safety_audit()
    test_demo_clean()
    print("bio_integrity_test.py: ALL PASSED")
