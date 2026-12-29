#!/usr/bin/env python3
"""Unit tests for fast research.py subcommands (query, path, batch) and story_check.py name index."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

ENGINE = pathlib.Path(__file__).resolve().parent.parent
DEMO = ENGINE / "demo"
ENV = {**os.environ, "FAMILY_TREE_DATA": str(DEMO)}


def run_res(*args: str, stdin: str | None = None) -> str:
    p = subprocess.run(
        [sys.executable, str(ENGINE / "research.py"), *args],
        input=stdin,
        env=ENV,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    return p.stdout


# 1. query subcommand
q_out = json.loads(run_res("query", "--direct", "--fields", "id,name,gen", "--limit", "10", "--json"))
assert isinstance(q_out, list) and len(q_out) > 0
assert all("id" in r and "name" in r and "gen" in r for r in q_out)

# 2. path subcommand
demo_people = json.loads((DEMO / "people.json").read_text(encoding="utf-8"))
with_parent = next(p for p in demo_people if p.get("parents"))
par_id = with_parent["parents"][0] if isinstance(with_parent["parents"][0], str) else with_parent["parents"][0]["id"]
p_out = json.loads(run_res("path", with_parent["id"], par_id, "--json"))
assert p_out["steps"] == 1 and "parent" in p_out["summary"]

# 3. batch subcommand
batch_in = "\n".join([
    json.dumps({"op": "search", "q": demo_people[0]["name"].split()[0], "limit": 3}),
    json.dumps({"op": "sql", "sql": "SELECT COUNT(*) AS n FROM people"}),
    json.dumps({"op": "path", "src": with_parent["id"], "dst": par_id}),
    json.dumps({"op": "person", "id": demo_people[0]["id"]}),
])
b_out = json.loads(run_res("batch", stdin=batch_in))
assert len(b_out) == 4
assert b_out[1]["rows"][0]["n"] == len(demo_people)
assert len(b_out[2]["path"]) == 2
assert b_out[3]["person"]["id"] == demo_people[0]["id"]

# 4. handoff subcommand (text, --json, and --out)
ho_text = run_res("handoff", "--limit", "5")
assert "# Research Handoff Snapshot" in ho_text
assert "Totals:" in ho_text
assert "Direct-Ancestor Brick Walls" in ho_text

ho_json = json.loads(run_res("handoff", "--limit", "5", "--json"))
assert ho_json["totals"]["total_people"] == len(demo_people)
for k in ("direct_ancestors", "living", "sources", "local_scans", "probable_parent_links", "brick_walls"):
    assert isinstance(ho_json["totals"][k], int)
assert isinstance(ho_json["probable_parent_links"], list) and len(ho_json["probable_parent_links"]) <= 5
assert isinstance(ho_json["brick_walls"], list) and len(ho_json["brick_walls"]) <= 5
assert isinstance(ho_json["ledger"]["ruled_out"], int)
assert isinstance(ho_json["ledger"]["negative_archives"], int)
assert isinstance(ho_json["recent_search_log"], list)

import tempfile
with tempfile.TemporaryDirectory() as td:
    out_file = pathlib.Path(td) / "handoff.md"
    run_res("handoff", "--limit", "4", "--out", str(out_file))
    assert "# Research Handoff Snapshot" in out_file.read_text(encoding="utf-8")

# 5. story_check.py indexed matcher matches naive regex matcher 100%
sys.path.insert(0, str(ENGINE))
import story_check as sc

names = sc.load_names(demo_people)
idx = sc._build_name_index(names)
sample_text = " ".join(p["name"] for p in demo_people[:5]) + " walked to the harbor."
assert sc.people_in(sample_text, names) == sc.people_in(sample_text, names, idx)

print("research_tools tests passed")
