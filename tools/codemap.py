#!/usr/bin/env python3
"""Emit a compact symbol & module map of family-tree-engine + web/ (< 800 tokens).

Run before searching or reading engine code so agents jump straight to the exact file and line.
Usage:
  python3 tools/codemap.py [filter_keyword]
"""
from __future__ import annotations

import pathlib
import re
import sys

ENGINE = pathlib.Path(__file__).resolve().parent.parent
PY_DEF_RE = re.compile(r"^(?:def|class)\s+([A-Za-z_]\w*)\b")
JS_DEF_RE = re.compile(r"^(?:function\s+([A-Za-z_$][\w$]*)\s*\(|const\s+([A-Z][A-Z0-9_]{2,})\s*=)")


def scan_file(path: pathlib.Path, pattern: re.Pattern[str]) -> list[tuple[int, str]]:
    hits: list[tuple[int, str]] = []
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        m = pattern.match(line)
        if m:
            sym = m.group(1) or (m.group(2) if m.lastindex and m.lastindex >= 2 else "")
            if sym and not sym.startswith("__"):
                hits.append((i, sym))
    return hits


def main() -> None:
    needle = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    print("=== family-tree-engine Module & Symbol Map ===")

    py_files = sorted(p for p in ENGINE.glob("*.py") if p.is_file())
    for p in py_files:
        syms = scan_file(p, PY_DEF_RE)
        if needle:
            syms = [(ln, s) for ln, s in syms if needle in s.lower() or needle in p.name.lower()]
            if not syms:
                continue
        n_lines = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
        preview = ", ".join(f"{s}:{ln}" for ln, s in syms[:18])
        more = f" (+{len(syms) - 18})" if len(syms) > 18 else ""
        print(f"  {p.name:20s} ({n_lines:4d}L) | {preview}{more}")

    web_dir = ENGINE / "web"
    if web_dir.is_dir():
        for name in ("styles.css", "body.html"):
            wp = web_dir / name
            if wp.is_file() and (not needle or needle in name):
                n_lines = len(wp.read_text(encoding="utf-8", errors="replace").splitlines())
                print(f"  web/{name:16s} ({n_lines:4d}L) | frontend asset")
        js_dir = web_dir / "js"
        if js_dir.is_dir():
            for jp in sorted(js_dir.glob("*.js")):
                syms = scan_file(jp, JS_DEF_RE)
                if needle:
                    syms = [(ln, s) for ln, s in syms if needle in s.lower() or needle in jp.name.lower()]
                    if not syms:
                        continue
                n_lines = len(jp.read_text(encoding="utf-8", errors="replace").splitlines())
                preview = ", ".join(f"{s}:{ln}" for ln, s in syms[:18])
                more = f" (+{len(syms) - 18})" if len(syms) > 18 else ""
                print(f"  web/js/{jp.name:21s} ({n_lines:4d}L) | {preview}{more}")


if __name__ == "__main__":
    main()
