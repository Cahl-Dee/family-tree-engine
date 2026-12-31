#!/usr/bin/env python3
"""Unit and CLI integration tests for bottlenecks.py, research.py bottlenecks, and Research UI."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

ENGINE = pathlib.Path(__file__).resolve().parent.parent
DEMO = ENGINE / "demo"
sys.path.insert(0, str(ENGINE))

import bottlenecks  # noqa: E402


def _run_res(*args: str, env: dict[str, str] | None = None) -> str:
    p = subprocess.run(
        [sys.executable, str(ENGINE / "research.py"), *args],
        env=env or os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    return p.stdout


def test_demo_analysis() -> None:
    people = json.loads((DEMO / "people.json").read_text(encoding="utf-8"))
    sources = json.loads((DEMO / "sources.json").read_text(encoding="utf-8"))
    site = json.loads((DEMO / "site.json").read_text(encoding="utf-8"))
    rules = json.loads((DEMO / "site_rules.json").read_text(encoding="utf-8"))
    ledger = json.loads((DEMO / "research_ledger.json").read_text(encoding="utf-8"))

    res = bottlenecks.analyze_bottlenecks(people, sources, site, rules, ledger)
    assert res["roots"] == ["maya_alder", "sam_alder"]
    assert res["reachable_ancestors"] == 40
    assert res["total_edges_audited"] == 40
    bns = res["bottlenecks"]
    assert len(bns) == 9

    top = bns[0]
    assert top["child_id"] == "heinrich_alder"
    assert top["parent_id"] == "friedrich_alder"
    assert top["status"] == "probable"
    assert top["min_depth"] == 2
    assert top["exclusive_ancestors"] == 6
    assert top["upstream_ancestors"] == 6
    assert top["shared_ancestors"] == 0
    assert top["lineage"] == "alder"
    assert top["ledger_status"] == "open"
    assert len(top["exclusive_ids"]) == 6

    by_edge = {(b["child_id"], b["parent_id"]): b for b in bns}
    assert by_edge[("salvatore_rossi", "gennaro_rossi")]["ledger_status"] == "exhausted"
    assert by_edge[("matthias_alder", "conrad_alder")]["ledger_status"] == "exhausted"
    assert "parish" in by_edge[("salvatore_rossi", "gennaro_rossi")]["next_question"].lower()


def test_pedigree_collapse_and_shared_ancestors() -> None:
    # Diamond DAG: root -> p1 (confirmed), root -> p2 (probable)
    # p1 -> shared_gp (confirmed), p1 -> p1_gp (confirmed)
    # p2 -> shared_gp (confirmed)
    # shared_gp -> ggp1 (confirmed), shared_gp -> ggp2 (confirmed)
    people = [
        {"id": "root", "name": "Root Person", "gen": 0, "parents": [{"id": "p1", "status": "confirmed"}, {"id": "p2", "status": "probable"}], "sources": ["s1"]},
        {"id": "p1", "name": "Parent One", "gen": 1, "parents": [{"id": "shared_gp", "status": "confirmed"}, {"id": "p1_gp", "status": "confirmed"}], "sources": ["s1"]},
        {"id": "p2", "name": "Parent Two", "gen": 1, "parents": [{"id": "shared_gp", "status": "confirmed"}], "sources": ["s1"]},
        {"id": "p1_gp", "name": "Unique GP", "gen": 2, "sources": ["s1"]},
        {"id": "shared_gp", "name": "Shared GP", "gen": 2, "parents": [{"id": "ggp1", "status": "confirmed"}, {"id": "ggp2", "status": "confirmed"}], "sources": ["s1"]},
        {"id": "ggp1", "name": "Great GP 1", "gen": 3, "sources": ["s1"]},
        {"id": "ggp2", "name": "Great GP 2", "gen": 3, "sources": ["s1"]},
    ]
    sources = {"s1": {"title": "Civil Register"}}
    res = bottlenecks.analyze_bottlenecks(people, sources, roots=["root"])
    assert res["reachable_ancestors"] == 6
    assert res["total_edges_audited"] == 7
    assert len(res["bottlenecks"]) == 1
    b = res["bottlenecks"][0]
    assert b["child_id"] == "root" and b["parent_id"] == "p2"
    # p2, shared_gp, ggp1, ggp2 = 4 upstream, but shared_gp/ggp1/ggp2 stay reachable via p1
    assert b["upstream_ancestors"] == 4
    assert b["exclusive_ancestors"] == 1
    assert b["exclusive_ids"] == ["p2"]
    assert b["shared_ancestors"] == 3


def test_cycle_safety() -> None:
    people = [
        {"id": "a", "name": "Alpha", "gen": 0, "parents": [{"id": "b", "status": "probable"}, {"id": "b", "status": "probable"}], "sources": ["s1"]},
        {"id": "b", "name": "Beta", "gen": 1, "parents": [{"id": "c", "status": "confirmed"}], "sources": ["s1"]},
        {"id": "c", "name": "Gamma", "gen": 2, "parents": [{"id": "a", "status": "confirmed"}], "sources": ["s1"]},
    ]
    res = bottlenecks.analyze_bottlenecks(people, None, roots=["a"])
    assert res["total_edges_audited"] == 3  # duplicate (a, b) entry is not double-counted
    assert len(res["bottlenecks"]) == 1
    b = res["bottlenecks"][0]
    assert b["child_id"] == "a" and b["parent_id"] == "b"
    assert b["upstream_ancestors"] == 3
    assert b["exclusive_ancestors"] == 2  # b, c (a is a root)


def test_thin_evidence_and_sources_none() -> None:
    people = [
        {
            "id": "child_a",
            "name": "Child A",
            "gen": 0,
            "parents": [
                {"id": "par_pub", "status": "confirmed"},
                {"id": "par_thin", "status": "confirmed"},
            ],
            "sources": ["s_ext"],
        },
        {"id": "par_pub", "name": "Public Parent", "gen": 1, "sources": ["fs_123", "s_pub_title"]},
        {"id": "par_thin", "name": "Thin Parent", "gen": 1, "sources": ["s_ext"]},
        {
            "id": "child_loc",
            "name": "Child Local",
            "gen": 0,
            "parents": [{"id": "par_thin", "status": "confirmed"}],
            "sources": ["s_loc"],
        },
    ]
    sources = {
        "fs_123": {"title": "Online record"},
        "s_pub_title": {"title": "FamilySearch public tree"},
        "s_ext": {"title": "External index", "url": "https://example.org/1"},
        "s_loc": {"title": "Scanned birth cert", "url": "documents/cert.png"},
    }

    # Without include_thin: only 0-non-public-source confirmed edges qualify
    res0 = bottlenecks.analyze_bottlenecks(people, sources, roots=["child_a"])
    assert len(res0["bottlenecks"]) == 1
    b0 = res0["bottlenecks"][0]
    assert b0["parent_id"] == "par_pub"
    assert b0["thin_evidence"] is True
    assert "thin_evidence:0_non_public_sources" in b0["reasons"]
    assert b0["parent_source_count"] == 0

    # With include_thin=True: child_a -> par_thin (1 non-public source, 0 local scans) also qualifies
    res1 = bottlenecks.analyze_bottlenecks(people, sources, roots=["child_a"], include_thin=True)
    assert {(b["child_id"], b["parent_id"]) for b in res1["bottlenecks"]} == {
        ("child_a", "par_pub"),
        ("child_a", "par_thin"),
    }

    # child_loc has 1 local scan, so include_thin=True does NOT flag child_loc -> par_thin
    res2 = bottlenecks.analyze_bottlenecks(people, sources, roots=["child_loc"], include_thin=True)
    assert res2["bottlenecks"] == []

    # Graceful when sources=None
    res_none = bottlenecks.analyze_bottlenecks(people, None, roots=["child_a"], include_thin=True)
    assert len(res_none["bottlenecks"]) == 2


def test_ledger_blocked_open_questions_and_ranking_filters() -> None:
    people = [
        {
            "id": "root_p",
            "name": "Root Person",
            "gen": 0,
            "parents": [
                {"id": "par_prob", "status": "probable"},
                {"id": "par_unpr", "status": "unproven"},
            ],
            "sources": ["s1"],
        },
        {"id": "par_prob", "name": "Heinrich Alder", "gen": 1, "sources": ["s1"]},
        {"id": "par_unpr", "name": "Maria Navarro", "gen": 1, "sources": ["s1"]},
    ]
    sources = {"s1": {"title": "Civil Register"}}
    ledger = {
        "negative_archives": [
            {
                "archive": "Bavaria Index",
                "target": "Henry Alder parents",  # Must NOT word-boundary match Heinrich Alder
                "status": "exhausted_negative",
                "gap_or_next": "Wrong person",
            },
            {
                "archive": "Diocesan Archive Madrid",
                "target": "Maria Navarro baptism",
                "status": "catalog_gap",
                "gap_or_next": "Unfilmed parish register in Madrid.",
            },
        ]
    }
    oq = """
    ## Open Questions
    - Check Munich civil birth record for Heinrich Alder (1882).
    """
    rules = {"lineage_seeds": [["par_prob", "paternal"], ["par_unpr", "maternal"]]}

    res = bottlenecks.analyze_bottlenecks(people, sources, None, rules, ledger, oq, roots=["root_p"])
    bns = res["bottlenecks"]
    assert len(bns) == 2
    # Both have exclusive=1, upstream=1, depth=0 -> unproven (risk=3) beats probable (risk=2)
    assert bns[0]["parent_id"] == "par_unpr"
    assert bns[0]["ledger_status"] == "blocked"
    assert bns[0]["next_question"] == "Unfilmed parish register in Madrid."
    assert bns[0]["lineage"] == "maternal"

    assert bns[1]["parent_id"] == "par_prob"
    assert bns[1]["ledger_status"] == "open"  # "Henry Alder" did NOT match "Heinrich Alder"
    assert "Munich civil birth record for Heinrich Alder" in bns[1]["next_question"]
    assert bns[1]["lineage"] == "paternal"

    # Filters
    f_status = bottlenecks.analyze_bottlenecks(people, sources, None, rules, ledger, oq, roots=["root_p"], status_filter="probable")
    assert [b["parent_id"] for b in f_status["bottlenecks"]] == ["par_prob"]
    f_lin = bottlenecks.analyze_bottlenecks(people, sources, None, rules, ledger, oq, roots=["root_p"], lineage_filter="maternal")
    assert [b["parent_id"] for b in f_lin["bottlenecks"]] == ["par_unpr"]
    f_gen = bottlenecks.analyze_bottlenecks(people, sources, None, rules, ledger, oq, roots=["root_p"], gen_filter=0)
    assert len(f_gen["bottlenecks"]) == 2
    f_gen_empty = bottlenecks.analyze_bottlenecks(people, sources, None, rules, ledger, oq, roots=["root_p"], gen_filter=2)
    assert f_gen_empty["bottlenecks"] == []


def test_cli_bottlenecks_handoff_and_queue() -> None:
    txt = _run_res("bottlenecks", "--data", str(DEMO))
    assert "LOAD-BEARING BOTTLENECKS" in txt
    assert "heinrich_alder" in txt

    js = json.loads(_run_res("bottlenecks", "--data", str(DEMO), "--json"))
    assert js["roots"] == ["maya_alder", "sam_alder"]
    assert js["bottlenecks"][0]["child_id"] == "heinrich_alder"
    assert js["bottlenecks"][0]["exclusive_ancestors"] == 6

    js_collat = json.loads(_run_res("bottlenecks", "--data", str(DEMO), "--root", "johann_alder_jr", "--limit", "5", "--json"))
    assert js_collat["roots"] == ["johann_alder_jr"]
    assert js_collat["bottlenecks"][0]["child_id"] == "johann_alder_jr"
    assert js_collat["bottlenecks"][0]["parent_id"] == "friedrich_alder"

    demo_env = {**os.environ, "FAMILY_TREE_DATA": str(DEMO)}
    ho_txt = _run_res("handoff", "--limit", "5", env=demo_env)
    assert "=== LOAD-BEARING BOTTLENECKS ===" in ho_txt
    ho_js = json.loads(_run_res("handoff", "--limit", "6", "--json", env=demo_env))
    assert isinstance(ho_js["top_bottlenecks"], list)
    assert len(ho_js["top_bottlenecks"]) == 5  # capped at min(5, limit)

    q_txt = _run_res("queue", "--branch", "alder", "--limit", "5", env=demo_env)
    assert "=== LOAD-BEARING BOTTLENECKS" in q_txt
    assert "heinrich_alder" in q_txt


def test_web_ui_syntax_and_selectors() -> None:
    js_path = ENGINE / "web" / "js" / "06_stories.js"
    subprocess.run(["node", "--check", str(js_path)], check=True)
    src = js_path.read_text(encoding="utf-8")
    for required in ("#ov-seg", "ov-seg", "reslist", "resq", "Supports ", "Apoya a ", "syncSlider"):
        assert required.lstrip("#") in src, f"Missing {required} in 06_stories.js"


def main() -> None:
    test_demo_analysis()
    test_pedigree_collapse_and_shared_ancestors()
    test_cycle_safety()
    test_thin_evidence_and_sources_none()
    test_ledger_blocked_open_questions_and_ranking_filters()
    test_cli_bottlenecks_handoff_and_queue()
    test_web_ui_syntax_and_selectors()
    print("bottlenecks tests passed")


if __name__ == "__main__":
    main()
