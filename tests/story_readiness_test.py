#!/usr/bin/env python3
"""Unit tests for story_check.py --readiness and write_stories mode handling."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE))

import story_check  # noqa: E402


def _write(d: Path, name: str, obj) -> None:
    (d / name).write_text(json.dumps(obj, indent=2), encoding="utf-8")


def _base_tree():
    return [
        {
            "id": "root_alex",
            "name": "Alex Rivera",
            "gen": 1,
            "living": True,
            "born": "1990",
            "birthplace": "Illinois, USA",
            "parents": [{"id": "par_pat", "status": "confirmed"}],
            "sources": ["src_user_seed"],
        },
        {
            "id": "par_pat",
            "name": "Pat Rivera",
            "gen": 2,
            "living": True,
            "born": "1960",
            "birthplace": "Illinois, USA",
            "parents": [
                {"id": "gp_mateo", "status": "confirmed"},
                {"id": "gp_rosa", "status": "confirmed"},
            ],
            "sources": ["src_user_seed"],
        },
        {
            "id": "gp_mateo",
            "name": "Mateo Rivera",
            "gen": 3,
            "living": False,
            "born": "1925",
            "died": "2001",
            "birthplace": "Ponce, Puerto Rico",
            "parents": [{"id": "ggp_luis", "status": "confirmed"}],
            "sources": ["src_user_seed"],
        },
        {
            "id": "ggp_luis",
            "name": "Luis Rivera",
            "gen": 4,
            "living": False,
            "born": "1898",
            "died": "1972",
            "birthplace": "Ponce, Puerto Rico",
            "sources": ["src_user_seed"],
        },
        {
            "id": "gp_rosa",
            "name": "Rosa Diaz",
            "gen": 3,
            "living": False,
            "born": "1928",
            "died": "2004",
            "birthplace": "San Juan, Puerto Rico",
            "sources": ["src_user_seed"],
        },
    ]


def test_thin_tree_not_ready():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _write(d, "site.json", {"title": "Test Tree", "root_ids": ["root_alex"]})
        _write(d, "people.json", _base_tree())
        _write(d, "sources.json", {"src_user_seed": {"title": "Family knowledge"}})
        rep = story_check.readiness(d)
        assert rep["write_stories"] == "sample"
        assert rep["recommended_action"] == "need_more_research", rep
        assert rep["best_branch"] is None
        mateo = next(b for b in rep["branches"] if b["id"] == "gp_mateo")
        assert mateo["status"] == "almost"  # has multi_gen hook, needs verified sources + more hooks
        assert any("verified sources" in m for m in mateo["missing"])
        rosa = next(b for b in rep["branches"] if b["id"] == "gp_rosa")
        assert rosa["status"] == "too_thin"


def test_rich_branch_triggers_sample_then_stops():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _write(d, "site.json", {"title": "Test Tree", "root_ids": ["root_alex"]})
        ppl = _base_tree()
        ppl[2]["deathplace"] = "Chicago, Illinois, USA"
        ppl[2]["notes"] = (
            "Mateo grew up near the harbor in Ponce before moving to Chicago in 1951 to work as a machinist "
            "and help support his siblings back home."
        )
        ppl[2]["sources"] = ["src_census_1930", "src_obit_2001"]
        ppl[3]["sources"] = ["src_census_1930"]
        # Also enrich Rosa's branch so we can test sample_done vs full
        ppl[4]["deathplace"] = "Chicago, Illinois, USA"
        ppl[4]["careers"] = [{"role": "Seamstress", "org": "Garment District", "years": "1952-1970", "confidence": "confirmed", "source": "src_rosa_obit"}]
        ppl[4]["notes"] = (
            "Rosa moved from San Juan to Chicago in the early 1950s and worked as a seamstress for nearly two decades "
            "while raising her children."
        )
        ppl[4]["sources"] = ["src_rosa_obit", "src_rosa_census"]
        _write(d, "people.json", ppl)
        _write(
            d,
            "sources.json",
            {
                "src_user_seed": {"title": "Family knowledge"},
                "src_census_1930": {"title": "1930 US Census", "url": "https://example.org/1930"},
                "src_obit_2001": {"title": "Chicago Tribune Obituary", "url": "https://example.org/2001"},
                "src_rosa_obit": {"title": "Rosa Diaz Obituary", "url": "https://example.org/rosa-obit"},
                "src_rosa_census": {"title": "1940 US Census", "url": "https://example.org/rosa-1940"},
            },
        )

        # 1. With 0 written chapters, default sample mode recommends writing 1 chapter
        rep = story_check.readiness(d)
        assert rep["recommended_action"] == "write_sample", rep
        assert rep["best_branch"] == "gp_mateo", rep
        assert rep["ready_count"] == 2

        # 2. Once 1 chapter is written, sample mode stops (sample_done)
        _write(
            d,
            "stories.json",
            {
                "chapters": [
                    {
                        "id": "mateo-ch",
                        "branch_person": "gp_mateo",
                        "title": {"en": "From Ponce to Chicago"},
                        "blocks": [{"type": "p", "en": "[[gp_mateo|Mateo Rivera]] left Ponce in 1951."}],
                    }
                ]
            },
        )
        rep2 = story_check.readiness(d)
        assert rep2["recommended_action"] == "sample_done", rep2
        assert rep2["written_chapters"] == 1
        assert rep2["ready_count"] == 1

        # 3. Enabling write_stories: "full" unlocks the remaining ready branch
        _write(d, "site.json", {"title": "Test Tree", "root_ids": ["root_alex"], "write_stories": "full"})
        rep3 = story_check.readiness(d)
        assert rep3["write_stories"] == "full"
        assert rep3["recommended_action"] == "write_more", rep3
        assert rep3["best_branch"] == "gp_rosa"

        # 4. Disabling write_stories: false -> skip_off
        _write(d, "site.json", {"title": "Test Tree", "root_ids": ["root_alex"], "write_stories": False})
        rep4 = story_check.readiness(d)
        assert rep4["write_stories"] == "off"
        assert rep4["recommended_action"] == "skip_off"


def test_cli_json_and_demo_mode():
    p = subprocess.run(
        [sys.executable, str(ENGINE / "story_check.py"), "--data", str(ENGINE / "demo"), "--readiness", "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    rep = json.loads(p.stdout)
    assert rep["write_stories"] == "full", rep
    assert rep["written_chapters"] >= 1


def test_explorer_emits_write_stories():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _write(d, "site.json", {"title": "Test Tree", "root_ids": ["root_alex"]})
        _write(d, "people.json", _base_tree())
        _write(d, "sources.json", {"src_user_seed": {"title": "Family knowledge"}})
        subprocess.run(
            [sys.executable, str(ENGINE / "explorer.py"), "--data", str(d), "--out", str(d)],
            check=True,
            capture_output=True,
            text=True,
        )
        html = (d / "explorer.html").read_text(encoding="utf-8")
        assert '"writeStories":"sample"' in html
        assert "Tree, Story, Map & Timeline" in html
        assert "<em>$1</em>" in html


def test_story_tips_catch_common_flaws():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _write(d, "site.json", {"title": "Test Tree", "root_ids": ["root_alex"]})
        ppl = _base_tree()
        ppl[2]["native_name"] = {"text": "ਮਤੇਓ", "lang": "pa"}
        ppl[2]["deathplace"] = "Chicago, Illinois, USA"
        ppl[2]["notes"] = (
            "Mateo walked down to the harbor every single morning before sunrise carrying a tin lunchbox "
            "and a worn leather satchel."
        )
        ppl[2]["sources"] = ["src_list_1972", "src_oral"]
        _write(d, "people.json", ppl)
        _write(
            d,
            "sources.json",
            {
                "src_user_seed": {"title": "Family knowledge"},
                "src_list_1972": {"title": "Staff Gradation List (1972)", "url": "https://example.org/1972"},
                "src_obit_2001": {"title": "Chicago Obituary (2001)", "url": "https://example.org/2001"},
                "src_oral": {"title": "Interview with Pat", "type": "oral_testimony", "informant": "Pat", "recorded": "2024"},
            },
        )
        _write(
            d,
            "stories.json",
            {
                "chapters": [
                    {
                        "id": "ch1",
                        "branch_person": "gp_mateo",
                        "title": {"en": "Test"},
                        "tree": True,
                        "tree_roles": {"gp_mateo": {"en": "Grandfather & informant"}},
                        "blocks": [
                            {
                                "type": "p",
                                "en": (
                                    "[[gp_mateo|Mateo Rivera]] retired in 1984.[^src_list_1972] "
                                    "Mateo walked down to the harbor every single morning before sunrise carrying a tin lunchbox.[^src_user_seed]"
                                ),
                            },
                            {
                                "type": "p",
                                "en": "He retired in 1984 with a quiet service legacy of hope.[^src_list_1972][^src_obit_2001]",
                            },
                        ],
                        "sources": ["src_list_1972", "src_obit_2001", "src_oral"],
                    }
                ],
                "timeline": [
                    {"year": 1930, "title": {"en": "Census"}, "body": {"en": "The 1930 census records Mateo in Ponce."}, "people": ["gp_mateo"], "chapter": "ch1"}
                ],
            },
        )
        tips = story_check.story_tips(d)
        joined = "\n".join(tips)
        assert "1984" in joined and "1972" in joined, tips
        assert "bare seed" in joined, tips
        assert "oral_testimony" in joined, tips
        assert "native_name" in joined, tips
        assert "12+ consecutive words" in joined, tips
        assert "archival jargon" in joined, tips
        assert "cliché" in joined, tips
        assert "route map" in joined, tips
        assert "record-forward" in joined, tips
        # Co-cited 1972 + 2001 on 1984 should NOT trigger an anachronism warning for the second paragraph
        assert sum("1984" in t for t in tips) == 1, tips


def test_cast_budget_and_book_pacing_tips():
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _write(d, "site.json", {"title": "Big Book", "root_ids": ["root_alex"]})
        ppl = _base_tree()
        for idx in range(1, 25):
            ppl.append(
                {
                    "id": f"anc_{idx}",
                    "name": f"Person{idx} Rivera",
                    "gen": 4,
                    "living": False,
                    "born": str(1880 + idx),
                    "died": str(1940 + idx),
                    "sources": ["src_ok"],
                }
            )
        _write(d, "people.json", ppl)
        _write(d, "sources.json", {"src_ok": {"title": "Archive Record (1950)", "url": "https://example.org/r"}})
        # 6 crowded chapters (each naming 6 deceased people in ~40 words -> fails cast budget, density, and book pacing)
        chapters = []
        for ci in range(6):
            group = [f"anc_{ci * 4 + k + 1}" for k in range(4)] + ["gp_mateo", "ggp_luis"]
            links = ", ".join(f"[[{pid}|Person {pid}]]" for pid in group)
            chapters.append(
                {
                    "id": f"ch_{ci}",
                    "branch_person": group[0],
                    "title": {"en": f"Chapter {ci}"},
                    "tree": True,
                    "ask_prompt": {"en": "What happened next?"},
                    "blocks": [{"type": "p", "en": f"In 1920 {links} lived in town and worked hard every day.[^src_ok]"}],
                    "sources": ["src_ok"],
                }
            )
        _write(d, "stories.json", {"chapters": chapters})
        tips = story_check.story_tips(d)
        joined = "\n".join(tips)
        assert "aim for 1–3 focal ancestors" in joined, tips
        assert "words per named person" in joined, tips
        assert "book pacing: avg" in joined, tips
        assert "chapters exceed 5 named people" in joined, tips
        assert "unique named people across 6 chapters" in joined, tips


if __name__ == "__main__":
    test_thin_tree_not_ready()
    test_rich_branch_triggers_sample_then_stops()
    test_cli_json_and_demo_mode()
    test_explorer_emits_write_stories()
    test_story_tips_catch_common_flaws()
    test_cast_budget_and_book_pacing_tips()
    print("story_readiness_test: ok")
