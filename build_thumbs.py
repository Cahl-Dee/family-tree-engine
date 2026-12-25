#!/usr/bin/env python3
"""Generate lightweight JPEG thumbnails for local family-tree images using macOS sips.

Mirrors every .jpg/.jpeg/.png/.webp image in documents/ and ancestry/media/ into
thumbs/<rel_path_stem>.jpg while skipping private_archive/, thumbs/, child/shows_child
photos, and up-to-date thumbnails (thumb mtime >= src mtime) unless --force is passed.

Sizing:
  - portraits/ paths: 240px max edge, JPEG quality 78
  - all other scans/photos/headstones: 480px max edge, JPEG quality 75

Usage:
  python3 build_thumbs.py [--data DIR] [--out DIR] [--force] [--workers N]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import pathlib
import re
import subprocess
import sys

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from privacy_rules import is_child_person

IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
SOURCE_DIRS = ("documents", "ancestry/media")
PORTRAIT_MAX_EDGE = 240
PORTRAIT_QUALITY = 78
DEFAULT_MAX_EDGE = 480
DEFAULT_QUALITY = 75


def thumb_rel_for(rel_posix: str) -> str:
    return "thumbs/" + re.sub(r"\.[^.]+$", ".jpg", rel_posix)


def collect_child_photo_paths(data_dir: pathlib.Path) -> set[str]:
    child_paths: set[str] = set()
    people_p = data_dir / "people.json"
    sources_p = data_dir / "sources.json"
    if not (people_p.is_file() and sources_p.is_file()):
        return child_paths

    people = json.loads(people_p.read_text(encoding="utf-8"))
    sources = json.loads(sources_p.read_text(encoding="utf-8"))

    kid_ids = {p["id"] for p in people if isinstance(p, dict) and is_child_person(p)}
    adult_photos = {
        p["photo"].strip()
        for p in people
        if isinstance(p, dict) and p.get("photo") and p.get("id") not in kid_ids
    }
    for p in people:
        if isinstance(p, dict) and p.get("id") in kid_ids and p.get("photo"):
            child_paths.add(str(p["photo"]).strip())
    if isinstance(sources, dict):
        for s in sources.values():
            if isinstance(s, dict) and s.get("shows_child"):
                for key in ("url", "local_file"):
                    val = s.get(key)
                    if isinstance(val, str) and val.strip():
                        child_paths.add(val.strip())
    return child_paths - adult_photos


def build_one(src: pathlib.Path, dst: pathlib.Path, max_edge: int, quality: int) -> tuple[str, bool, str]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.tmp.{os.getpid()}.jpg")
    cmd = [
        "sips",
        "-s", "format", "jpeg",
        "-s", "formatOptions", str(quality),
        "-Z", str(max_edge),
        str(src),
        "--out", str(tmp),
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
            if tmp.exists():
                tmp.unlink()
            err = (res.stderr or "").strip() or f"sips exited with code {res.returncode}"
            return (str(src), False, err)
        tmp.replace(dst)
        return (str(src), True, "")
    except Exception as exc:
        if tmp.exists():
            tmp.unlink()
        return (str(src), False, str(exc))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate thumbnails for family-tree images using macOS sips.")
    parser.add_argument("--data", default=".", help="Repository/data root containing documents/ and ancestry/media/")
    parser.add_argument("--out", default=None, help="Output root where thumbs/ is written (default: same as --data)")
    parser.add_argument("--force", action="store_true", help="Regenerate all thumbnails even when up-to-date")
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4), help="Parallel sips worker count")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data).resolve()
    out_dir = pathlib.Path(args.out).resolve() if args.out else data_dir
    child_paths = collect_child_photo_paths(data_dir)

    jobs: list[tuple[pathlib.Path, pathlib.Path, int, int]] = []
    skipped = 0
    removed_child = 0

    for rel_root in SOURCE_DIRS:
        base = data_dir / rel_root
        if not base.is_dir():
            continue
        for src in sorted(base.rglob("*")):
            if not src.is_file():
                continue
            if src.suffix.lower() not in IMG_EXTS:
                continue
            rel = src.relative_to(data_dir)
            if "thumbs" in rel.parts or "private_archive" in rel.parts:
                continue
            rel_posix = rel.as_posix()
            dst = out_dir / thumb_rel_for(rel_posix)
            if rel_posix in child_paths:
                if dst.is_file():
                    dst.unlink()
                    removed_child += 1
                continue
            if not args.force and dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime:
                skipped += 1
                continue
            is_portrait = "portraits" in rel.parts
            max_edge = PORTRAIT_MAX_EDGE if is_portrait else DEFAULT_MAX_EDGE
            quality = PORTRAIT_QUALITY if is_portrait else DEFAULT_QUALITY
            jobs.append((src, dst, max_edge, quality))

    built = 0
    failed: list[tuple[str, str]] = []
    if jobs:
        workers = max(1, args.workers)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(build_one, src, dst, me, q) for src, dst, me, q in jobs]
            for fut in as_completed(futs):
                src_s, ok, err = fut.result()
                if ok:
                    built += 1
                else:
                    failed.append((src_s, err))

    extra = f", removed {removed_child} child thumb(s)" if removed_child else ""
    print(f"build_thumbs: {built} built, {skipped} up-to-date, {len(failed)} failed{extra}")
    if failed:
        for src_s, err in failed:
            print(f"  FAILED {src_s}: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
