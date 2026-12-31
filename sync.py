#!/usr/bin/env python3
"""Sync runtime files from family-tree-engine into a consumer data repo and rebuild all generated views.

Usage:
  python3 engine/sync.py --data . --out . [--no-build]
"""
import argparse
import pathlib
import shutil
import subprocess
import sys

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent

SYNC_FILES = [
    "middleware.js",
    "vercel_build.py",
    "api/_auth.js",
    "api/_tree.js",
    "api/ask.js",
    "api/auth/logout.js",
    "api/auth/me.js",
    "api/auth/request.js",
    "api/auth/verify.js",
]


def main():
    parser = argparse.ArgumentParser(description="Sync engine runtime files into a data repo and rebuild views.")
    parser.add_argument("--data", default=".", help="Data directory containing people.json, sources.json, site.json")
    parser.add_argument("--out", default=".", help="Target repo output directory")
    parser.add_argument("--no-build", action="store_true", help="Only sync runtime JS files without running build/explorer")
    parser.add_argument("--geocode", action="store_true", help="Pass --geocode to explorer.py to resolve uncached towns via Nominatim")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data).resolve()
    out_dir = pathlib.Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    for rel in SYNC_FILES:
        src = ENGINE_ROOT / rel
        dst = out_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    print(f"Synced {len(SYNC_FILES)} runtime files from {ENGINE_ROOT.name} -> {out_dir}")

    if not args.no_build:
        build_cmd = [sys.executable, str(ENGINE_ROOT / "build.py"), "--data", str(data_dir), "--out", str(out_dir)]
        exp_cmd = [sys.executable, str(ENGINE_ROOT / "explorer.py"), "--data", str(data_dir), "--out", str(out_dir)]
        if args.geocode:
            exp_cmd.append("--geocode")
        procs = [subprocess.Popen(build_cmd), subprocess.Popen(exp_cmd)]
        for proc in procs:
            rc = proc.wait()
            if rc != 0:
                raise subprocess.CalledProcessError(rc, proc.args)


if __name__ == "__main__":
    main()
