#!/usr/bin/env python3
"""Regression tests for explorer.py career category classification.

Extracts the live CAREER_CATS / classifyCareerEntry JS from explorer.py and
executes it in Node.js so any regex precedence collision (like 'merchant' in
business shadowing 'merchant marine' in military, or bare 'wwii' in summaries
falsely tagging civilian jobs as military) breaks CI immediately.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent


def extract_classifier_js() -> str:
    js_path = ENGINE_ROOT / "web" / "js" / "01_core.js"
    src = (js_path if js_path.exists() else ENGINE_ROOT / "explorer.py").read_text(encoding="utf-8")
    start = src.index("const CAREER_CATS=[")
    end = src.index("function careerProfile(", start)
    block = src[start:end]
    return (
        "function fold(s){return String(s||'').normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();}\n"
        + block
        + "\nconst cases = JSON.parse(process.argv[1]);\n"
        + "const out = cases.map(c => classifyCareerEntry(c));\n"
        + "process.stdout.write(JSON.stringify(out));\n"
    )


def classify_batch(entries: list[dict]) -> list[str]:
    js = extract_classifier_js()
    proc = subprocess.run(
        ["node", "-e", js, json.dumps(entries)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def main() -> int:
    cases = [
        # Military branch precedence regressions
        (
            {"role": "U.S. Merchant Marine mariner (WWII)", "org": "U.S. Merchant Marine"},
            "military",
            "Merchant Marine must not be stolen by business 'merchant'",
        ),
        (
            {"role": "U.S. Navy Sailor (WWII)", "org": "U.S. Navy"},
            "military",
            "U.S. Navy Sailor must not be stolen by craft 'sailor'",
        ),
        (
            {"role": "Sergeant, Air Transport Command (WWII)", "org": "U.S. Army Air Forces"},
            "military",
            "USAAF Sergeant must classify as military",
        ),
        (
            {"role": "Private, U.S. Army (WWII)", "org": "United States Army"},
            "military",
            "Army Private must classify as military",
        ),
        (
            {"role": "Private First Class, Tank Crewman", "org": "U.S. Army, 741st Tank Battalion"},
            "military",
            "Tank Crewman PFC must classify as military",
        ),
        (
            {"role": "Staff Sergeant (Aviation)", "org": "U.S. Marine Corps Reserve"},
            "military",
            "USMC Staff Sergeant must classify as military",
        ),
        # Civilian jobs citing WWII draft cards must NOT false-match military
        (
            {
                "role": "Employee",
                "org": "Hanson-Elliott Corp.",
                "summary": "Registered on Oct 1940 WWII Draft Registration Card.",
            },
            "other",
            "Civilian employee citing WWII draft card must not classify as military",
        ),
        (
            {
                "role": "Woodworker (Contracting)",
                "org": "",
                "summary": "Lived on Shepherd Ave., Brooklyn.",
            },
            "craft",
            "Woodworker on Shepherd Ave must classify as craft, not farming",
        ),
        (
            {"role": "Schoolteacher", "org": ""},
            "education",
            "Compound 'Schoolteacher' must classify as education",
        ),
        # Civilian coach at military academy must remain education (role wins over org)
        (
            {"role": "Assistant Men's Lacrosse Coach", "org": "U.S. Merchant Marine Academy"},
            "education",
            "Lacrosse Coach at Merchant Marine Academy must classify as education",
        ),
        # Civilian merchant still classifies as business
        (
            {"role": "Merchant", "org": "General Store"},
            "business",
            "Plain Merchant must still classify as business",
        ),
        # Private practice physician must NOT match 'private' in military
        (
            {"role": "Dermatologist (M.D.)", "org": "Private Dermatology Practice"},
            "healthcare",
            "Doctor in private practice must classify as healthcare, not military",
        ),
    ]

    got = classify_batch([c[0] for c in cases])
    failures = []
    for (entry, expected, reason), actual in zip(cases, got):
        if actual != expected:
            failures.append(f"FAIL: {reason} — got {actual!r}, expected {expected!r} for {entry!r}")

    if failures:
        for f in failures:
            print(f, file=sys.stderr)
        return 1
    print(f"career_classify_test.py PASSED ({len(cases)} cases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
