#!/usr/bin/env python3
"""Safely prune merged, clean git worktrees and stale local branches, then run git gc.

Only removes worktrees that are BOTH:
  1. Ancestors of origin/main (already merged), AND
  2. Clean (`git status --porcelain` is empty).
Active, dirty, or unmerged worktrees are never touched.

Usage:
  python3 tools/prune_worktrees.py [--repo DIR] [--dry-run] [--gc-now]
"""
from __future__ import annotations

import argparse
import os
import pathlib
import shutil
import subprocess
import sys


def parse_worktrees(repo: pathlib.Path) -> list[dict[str, str]]:
    out = subprocess.check_output(["git", "-C", str(repo), "worktree", "list", "--porcelain"], text=True)
    wts: list[dict[str, str]] = []
    cur: dict[str, str] = {}
    for line in out.splitlines():
        if line.startswith("worktree "):
            if cur:
                wts.append(cur)
            cur = {"path": line[9:]}
        elif line.startswith("HEAD "):
            cur["head"] = line[5:]
        elif line.startswith("branch "):
            cur["branch"] = line[7:].replace("refs/heads/", "")
    if cur:
        wts.append(cur)
    return wts


def prune_repo(repo: pathlib.Path, dry_run: bool = False, gc_now: bool = False) -> None:
    repo = repo.resolve()
    subprocess.run(["git", "-C", str(repo), "fetch", "origin"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wts = parse_worktrees(repo)
    removed = 0
    kept = []

    for w in wts[1:]:  # never touch primary checkout
        p = w["path"]
        br = w.get("branch", "")
        if not os.path.exists(p):
            removed += 1
            continue
        st = subprocess.run(
            ["git", "-C", p, "status", "--porcelain"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ).stdout.strip()
        is_merged = (
            subprocess.run(
                ["git", "-C", str(repo), "merge-base", "--is-ancestor", w.get("head", ""), "origin/main"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ).returncode
            == 0
        )
        if is_merged and not st:
            if dry_run:
                print(f"  [dry-run] would remove {p} [{br}]")
            else:
                r = subprocess.run(["git", "-C", str(repo), "worktree", "remove", p], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if r.returncode != 0:
                    shutil.rmtree(p, ignore_errors=True)
                if br and br != "main":
                    subprocess.run(["git", "-C", str(repo), "branch", "-d", br], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            removed += 1
        else:
            kept.append((p, br, bool(st), is_merged))

    del_br = 0
    if not dry_run:
        subprocess.run(["git", "-C", str(repo), "worktree", "prune"], check=True)
        merged_brs = subprocess.check_output(["git", "-C", str(repo), "branch", "--merged", "origin/main"], text=True).splitlines()
        for b in merged_brs:
            b = b.strip()
            if not b or b.startswith(("*", "+")) or b == "main":
                continue
            if subprocess.run(["git", "-C", str(repo), "branch", "-d", b], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                del_br += 1
        if gc_now:
            subprocess.run(["git", "-C", str(repo), "gc", "--prune=now"], check=True)
        else:
            subprocess.run(["git", "-C", str(repo), "gc", "--auto"], check=True)

    print(f"{repo.name}: removed {removed} merged/clean worktree(s), deleted {del_br} merged branch(es), kept {len(kept)} active")
    for p, br, dirty, mrg in kept:
        print(f"  kept: {p} [{br}] dirty={dirty} merged={mrg}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", default=".", type=pathlib.Path, help="Git repository path (default: .)")
    ap.add_argument("--dry-run", action="store_true", help="List worktrees that would be removed without deleting")
    ap.add_argument("--gc-now", action="store_true", help="Run full `git gc --prune=now` instead of `git gc --auto`")
    args = ap.parse_args()
    prune_repo(args.repo, dry_run=args.dry_run, gc_now=args.gc_now)


if __name__ == "__main__":
    main()
