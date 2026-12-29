#!/usr/bin/env python3
"""Vercel build step: generate explorer.html/api data when engine/ is present, assemble public/, and strip child photos."""
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(".").resolve()
ENGINE_EXP = ROOT / "engine" / "explorer.py"
if ENGINE_EXP.is_file() and (ROOT / "people.json").is_file():
    subprocess.check_call([sys.executable, str(ENGINE_EXP), "--data", str(ROOT), "--out", str(ROOT)])

PUB = ROOT / "public"
if PUB.exists():
    shutil.rmtree(PUB)
PUB.mkdir(parents=True)

shutil.copy2(ROOT / "explorer.html", PUB / "index.html")
shutil.copy2(ROOT / "login.html", PUB / "login.html")

if (ROOT / "documents").is_dir():
    shutil.copytree(ROOT / "documents", PUB / "documents")
if (ROOT / "ancestry" / "media").is_dir():
    (PUB / "ancestry").mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "ancestry" / "media", PUB / "ancestry" / "media")
if (ROOT / "thumbs").is_dir():
    shutil.copytree(ROOT / "thumbs", PUB / "thumbs")

child_list = ROOT / "child_photos.txt"
if child_list.is_file():
    for raw in child_list.read_text(encoding="utf-8").splitlines():
        rel = raw.strip()
        if not rel:
            continue
        for candidate in (PUB / rel, PUB / ("thumbs/" + re.sub(r"\.[^.]+$", ".jpg", rel))):
            target = candidate.resolve()
            try:
                target.relative_to(PUB)
            except ValueError:
                continue
            if target.is_file():
                target.unlink()
