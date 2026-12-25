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

IMG_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
SKIP_DIRS = frozenset({"thumbs", "private_archive"})
SOURCE_DIRS = ("documents", "ancestry/media")
PORTRAIT_MAX_EDGE = 240
PORTRAIT_QUALITY = 78
DEFAULT_MAX_EDGE = 480
DEFAULT_QUALITY = 75
_EXT_RE = re.compile(r"\.[^.]+$")


def thumb_rel_for(rel_posix: str) -> str:
    return "thumbs/" + _EXT_RE.sub(".jpg", rel_posix)


def collect_child_photo_paths(data_dir: pathlib.Path) -> set[str]:
    child_paths: set[str] = set()
    people_p = data_dir / "people.json"
    sources_p = data_dir / "sources.json"
    if not (people_p.is_file() and sources_p.is_file()):
        return child_paths

    people = json.loads(people_p.read_text(encoding="utf-8"))
    sources = json.loads(sources_p.read_text(encoding="utf-8"))

    adult_photos: set[str] = set()
    for p in people:
        if not isinstance(p, dict):
            continue
        ph = p.get("photo")
        if not ph:
            continue
        ph_s = str(ph).strip()
        if is_child_person(p):
            child_paths.add(ph_s)
        else:
            adult_photos.add(ph_s)
    if isinstance(sources, dict):
        for s in sources.values():
            if isinstance(s, dict) and s.get("shows_child"):
                for key in ("url", "local_file"):
                    val = s.get(key)
                    if isinstance(val, str) and val.strip():
                        child_paths.add(val.strip())
    return child_paths - adult_photos


def build_one(src: str, dst: str, max_edge: int, quality: int) -> tuple[str, bool, str]:
    dst_dir, dst_name = os.path.split(dst)
    tmp = os.path.join(dst_dir, f".{dst_name}.tmp.{os.getpid()}.jpg")
    cmd = [
        "sips",
        "-s", "format", "jpeg",
        "-s", "formatOptions", str(quality),
        "-Z", str(max_edge),
        src,
        "--out", tmp,
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if res.returncode != 0:
            if os.path.exists(tmp):
                os.unlink(tmp)
            err = (res.stderr or "").strip() or f"sips exited with code {res.returncode}"
            return (src, False, err)
        try:
            st = os.stat(tmp)
        except OSError:
            st = None
        if st is None or st.st_size == 0:
            if st is not None:
                os.unlink(tmp)
            return (src, False, f"sips produced empty output for {src}")
        os.replace(tmp, dst)
        return (src, True, "")
    except Exception as exc:
        if os.path.exists(tmp):
            os.unlink(tmp)
        return (src, False, str(exc))


def _scan_source_dir(
    base_dir: str,
    rel_prefix: str,
    out_dir_str: str,
    child_paths: set[str],
    force: bool,
    jobs: list[tuple[str, str, int, int]],
) -> tuple[int, int]:
    skipped = 0
    removed_child = 0
    stack: list[tuple[str, str, bool]] = [(base_dir, rel_prefix, "portraits" in rel_prefix.split("/"))]
    while stack:
        cur_dir, cur_rel, in_portraits = stack.pop()
        with os.scandir(cur_dir) as it:
            for entry in it:
                name = entry.name
                if entry.is_dir(follow_symlinks=False):
                    if name in SKIP_DIRS:
                        continue
                    sub_rel = f"{cur_rel}/{name}"
                    stack.append((entry.path, sub_rel, in_portraits or name == "portraits"))
                elif entry.is_file(follow_symlinks=False):
                    dot = name.rfind(".")
                    if dot == -1 or name[dot:].lower() not in IMG_EXTS:
                        continue
                    rel_posix = f"{cur_rel}/{name}"
                    dst_rel = f"thumbs/{cur_rel}/{name[:dot]}.jpg"
                    dst_path = os.path.join(out_dir_str, dst_rel)
                    if rel_posix in child_paths:
                        try:
                            os.unlink(dst_path)
                            removed_child += 1
                        except FileNotFoundError:
                            pass
                        continue
                    if not force:
                        try:
                            dst_st = os.stat(dst_path)
                            if dst_st.st_size > 0 and dst_st.st_mtime_ns >= entry.stat(follow_symlinks=False).st_mtime_ns:
                                skipped += 1
                                continue
                        except FileNotFoundError:
                            pass
                    max_edge = PORTRAIT_MAX_EDGE if in_portraits else DEFAULT_MAX_EDGE
                    quality = PORTRAIT_QUALITY if in_portraits else DEFAULT_QUALITY
                    jobs.append((entry.path, dst_path, max_edge, quality))
    return skipped, removed_child


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate thumbnails for family-tree images using macOS sips.")
    parser.add_argument("--data", default=".", help="Repository/data root containing documents/ and ancestry/media/")
    parser.add_argument("--out", default=None, help="Output root where thumbs/ is written (default: same as --data)")
    parser.add_argument("--force", action="store_true", help="Regenerate all thumbnails even when up-to-date")
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4), help="Parallel sips worker count")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data).resolve()
    out_dir = pathlib.Path(args.out).resolve() if args.out else data_dir
    data_dir_str = str(data_dir)
    out_dir_str = str(out_dir)
    child_paths = collect_child_photo_paths(data_dir)

    jobs: list[tuple[str, str, int, int]] = []
    skipped = 0
    removed_child = 0

    for rel_root in SOURCE_DIRS:
        base = os.path.join(data_dir_str, rel_root)
        if not os.path.isdir(base):
            continue
        s, r = _scan_source_dir(base, rel_root, out_dir_str, child_paths, args.force, jobs)
        skipped += s
        removed_child += r

    built = 0
    failed: list[tuple[str, str]] = []
    if jobs:
        # Pre-create destination directories once instead of per-file inside worker threads.
        for dst_dir in {os.path.dirname(dst) for _, dst, _, _ in jobs}:
            os.makedirs(dst_dir, exist_ok=True)
        workers = max(1, min(args.workers, len(jobs)))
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
