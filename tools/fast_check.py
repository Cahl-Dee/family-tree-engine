#!/usr/bin/env python3
"""Run all non-browser engine validation, syntax, and unit tests in parallel (~0.5s total).

Usage:
  python3 tools/fast_check.py [--with-browser]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import pathlib
import subprocess
import sys
import time

ENGINE = pathlib.Path(__file__).resolve().parent.parent


def _run(label: str, cmd: list[str], cwd: pathlib.Path = ENGINE) -> tuple[str, int, float, str]:
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return label, p.returncode, (time.perf_counter() - t0) * 1000, p.stdout.strip()


def _check_web_js_syntax() -> tuple[str, int, float, str]:
    """Syntax-check all concatenated web/js/*.js in a single node invocation (~15 ms)."""
    t0 = time.perf_counter()
    js_dir = ENGINE / "web" / "js"
    if not js_dir.is_dir():
        return "web/js syntax", 0, 0.0, "skipped (no web/js)"
    combined = "\n".join(p.read_text(encoding="utf-8") for p in sorted(js_dir.glob("*.js")))
    # Replace build-time __DATA__ placeholder with {} for pure JS syntax validation
    combined = combined.replace("__DATA__", "{}")
    p = subprocess.run(["node", "--check", "-"], input=combined, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return "web/js syntax", p.returncode, (time.perf_counter() - t0) * 1000, p.stdout.strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--with-browser", action="store_true", help="Also run privacy_test.py after fast checks")
    args = ap.parse_args()

    t_all = time.perf_counter()
    tasks: list[tuple[str, list[str]]] = [
        ("check_integrity demo", [sys.executable, "check_integrity.py", "--data", "demo"]),
        ("story_check demo", [sys.executable, "story_check.py", "--data", "demo"]),
        ("auth.test.mjs", ["node", "tests/auth.test.mjs"]),
        ("ask.test.mjs", ["node", "tests/ask.test.mjs"]),
        ("ask_regressions.test.mjs", ["node", "tests/ask_regressions.test.mjs"]),
        ("tory_eval.test.mjs", ["node", "tests/tory_eval.test.mjs"]),
        ("connection.test.mjs", ["node", "tests/connection.test.mjs"]),
        ("country_colors.test.mjs", ["node", "tests/country_colors.test.mjs"]),
        ("story_map.test.mjs", ["node", "tests/story_map.test.mjs"]),
        ("kinship_packs.test.mjs", ["node", "tests/kinship_packs.test.mjs"]),
        ("heritage_test.py", [sys.executable, "tests/heritage_test.py"]),
        ("geocoder_test.py", [sys.executable, "tests/geocoder_test.py"]),
        ("name_format_test.py", [sys.executable, "tests/name_format_test.py"]),
        ("career_classify_test.py", [sys.executable, "tests/career_classify_test.py"]),
        ("migrations_test.py", [sys.executable, "tests/migrations_test.py"]),
        ("languages_test.py", [sys.executable, "tests/languages_test.py"]),
        ("media_integrity_test.py", [sys.executable, "tests/media_integrity_test.py"]),
        ("research_tools_test.py", [sys.executable, "tests/research_tools_test.py"]),
        ("archive_discovery_test.py", [sys.executable, "tests/archive_discovery_test.py"]),
        ("research_local_sources_test.py", [sys.executable, "tests/research_local_sources_test.py"]),
        ("bottlenecks_test.py", [sys.executable, "tests/bottlenecks_test.py"]),
        ("bio_integrity_test.py", [sys.executable, "tests/bio_integrity_test.py"]),
        ("verify_html_test.py", [sys.executable, "tests/verify_html_test.py"]),
        ("gedcom_test.py", [sys.executable, "tests/gedcom_test.py"]),
        ("gedcom_privacy_hardening_test.py", [sys.executable, "tests/gedcom_privacy_hardening_test.py"]),
        ("media_safety_test.py", [sys.executable, "tests/media_safety_test.py"]),
        ("archive_and_ocr_tools_test.py", [sys.executable, "tests/archive_and_ocr_tools_test.py"]),
        ("rules_bite_test.py", [sys.executable, "tests/rules_bite_test.py"]),
        ("wipe_and_overlays_test.py", [sys.executable, "tests/wipe_and_overlays_test.py"]),
        ("global_ancestries_test.py", [sys.executable, "tests/global_ancestries_test.py"]),
        ("init_tree_test.py", [sys.executable, "tests/init_tree_test.py"]),
        ("story_readiness_test.py", [sys.executable, "tests/story_readiness_test.py"]),
    ]

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_run, label, cmd) for label, cmd in tasks]
        futs.append(ex.submit(_check_web_js_syntax))
        if args.with_browser:
            futs.append(ex.submit(_run, "privacy_test.py", [sys.executable, "tests/privacy_test.py"]))
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    failed = 0
    for label, rc, ms, out in sorted(results):
        status = "OK  " if rc == 0 else "FAIL"
        print(f"  [{status}] {label:25s} {ms:6.1f} ms")
        if rc != 0:
            failed += 1
            if out:
                print("    " + "\n    ".join(out.splitlines()[-15:]))

    total_ms = (time.perf_counter() - t_all) * 1000
    print(f"fast_check: {len(results) - failed}/{len(results)} passed in {total_ms:.0f} ms")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
