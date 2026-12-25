#!/usr/bin/env python3
"""Integrity & anti-overwrite guard for family-tree data repositories.

Usage:
  python3 check_integrity.py [--data DIR]                    # validate current working tree
  python3 check_integrity.py [--data DIR] --base origin/main # also fail if people/sources/aliases/docs were dropped vs base
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from privacy_rules import (
    CONFIDENCE_VALUES,
    MONTH_RE,
    check_living_pii_text,
    is_child_person,
    is_living_privacy,
    is_private_site_source,
    load_site_and_rules,
    validate_living_career_place,
)


def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def git_show_json(repo_root: pathlib.Path, ref: str, relpath: str):
    out = subprocess.check_output(["git", "show", f"{ref}:{relpath}"], cwd=repo_root, text=True)
    return json.loads(out)


def git_ls_tree(repo_root: pathlib.Path, ref: str, prefix: str = ""):
    cmd = ["git", "ls-tree", "-r", "--name-only", ref]
    if prefix:
        cmd.append(prefix)
    out = subprocess.check_output(cmd, cwd=repo_root, text=True)
    return set(out.splitlines())


def check_current_tree(data_dir: pathlib.Path, errors: list[str]):
    _, rules = load_site_and_rules(data_dir)
    people = load_json(data_dir / "people.json")
    sources = load_json(data_dir / "sources.json")

    if not isinstance(people, list) or len(people) == 0:
        errors.append("people.json must be a non-empty list")
        return people, sources
    if not isinstance(sources, dict) or len(sources) == 0:
        errors.append("sources.json must be a non-empty dict")
        return people, sources

    by_id = {}
    for p in people:
        pid = p.get("id")
        if not pid:
            errors.append(f"Person missing id: {p}")
            continue
        if pid in by_id:
            errors.append(f"Duplicate person id: {pid}")
        by_id[pid] = p

    for p in people:
        pid = p["id"]
        for rel_field in ("parents", "spouses"):
            for rel in p.get(rel_field, []):
                if rel["id"] not in by_id:
                    errors.append(f"{pid}.{rel_field} references unknown id: {rel['id']}")
                if rel.get("status") not in ("confirmed", "probable", "unproven"):
                    errors.append(f"{pid}.{rel_field}({rel['id']}) has invalid status: {rel.get('status')}")
        for sib in p.get("siblings", []):
            if sib not in by_id:
                errors.append(f"{pid}.siblings references unknown id: {sib}")
        for sid in p.get("sources", []):
            if sid not in sources:
                errors.append(f"{pid}.sources references unknown source id: {sid}")
        for on in p.get("other_names", []):
            if not isinstance(on, dict) or not on.get("name"):
                errors.append(f"{pid}.other_names has malformed entry: {on}")
        for rel in p.get("spouses", []):
            other = by_id.get(rel["id"])
            if other and not any(x["id"] == pid for x in other.get("spouses", [])):
                errors.append(f"Asymmetric spouse link: {pid} -> {rel['id']} (run `python3 research.py fix-links`)")
        for sib in p.get("siblings", []):
            other = by_id.get(sib)
            if other and pid not in other.get("siblings", []):
                errors.append(f"Asymmetric sibling link: {pid} -> {sib} (run `python3 research.py fix-links`)")
        if p.get("living") and MONTH_RE.search(p.get("born", "")):
            errors.append(f"Privacy violation: living person {pid} has exact month/day DOB ({p.get('born')!r})")
        if p.get("under13"):
            for forbidden in ("born", "birthplace", "died", "buried", "careers", "news"):
                if p.get(forbidden):
                    errors.append(f"Privacy violation: under13 person {pid} has forbidden field {forbidden}={p[forbidden]!r}")
        if is_child_person(p) and (p.get("careers") or p.get("news")):
            errors.append(f"Privacy violation: child/under13 person {pid} cannot have careers or news")
        lv = is_living_privacy(p, rules)
        for idx, c in enumerate(p.get("careers", [])):
            if not isinstance(c, dict) or not str(c.get("role") or "").strip():
                errors.append(f"{pid}.careers[{idx}] has malformed entry: {c}")
                continue
            if c.get("confidence") not in CONFIDENCE_VALUES:
                errors.append(f"{pid}.careers[{idx}] has invalid confidence: {c.get('confidence')!r}")
            src = c.get("source")
            if not src or not isinstance(src, str):
                errors.append(f"{pid}.careers[{idx}] missing required source")
            elif src not in sources:
                errors.append(f"{pid}.careers[{idx}] references unknown source: {src}")
            else:
                sdata = sources[src]
                if is_private_site_source(src, sdata.get("title", ""), rules) or "private_archive" in (sdata.get("url", "") + sdata.get("local_file", "")).lower():
                    errors.append(f"{pid}.careers[{idx}] cites private source: {src}")
            if lv:
                pl = (c.get("place") or "").strip()
                if pl and not validate_living_career_place(pl, rules):
                    errors.append(f"Privacy violation: living {pid}.careers[{idx}].place={pl!r} must be State/Region, Country or bare Country")
                for fld in ("role", "org", "place", "summary"):
                    val = str(c.get(fld) or "")
                    for msg in check_living_pii_text(val, f"{pid}.careers[{idx}].{fld}", rules):
                        errors.append(f"Privacy violation: living {msg} ({val!r})")
        for idx, nw in enumerate(p.get("news", [])):
            if not isinstance(nw, dict) or not str(nw.get("title") or "").strip():
                errors.append(f"{pid}.news[{idx}] has malformed entry: {nw}")
                continue
            if nw.get("confidence") not in CONFIDENCE_VALUES:
                errors.append(f"{pid}.news[{idx}] has invalid confidence: {nw.get('confidence')!r}")
            src = nw.get("source")
            if not src or not isinstance(src, str):
                errors.append(f"{pid}.news[{idx}] missing required source")
            elif src not in sources:
                errors.append(f"{pid}.news[{idx}] references unknown source: {src}")
            else:
                sdata = sources[src]
                if is_private_site_source(src, sdata.get("title", ""), rules) or "private_archive" in (sdata.get("url", "") + sdata.get("local_file", "")).lower():
                    errors.append(f"{pid}.news[{idx}] cites private source: {src}")
            nu = (nw.get("url") or "").strip()
            if nu:
                if "private_archive" in nu.lower():
                    errors.append(f"{pid}.news[{idx}] url references private_archive: {nu}")
                elif not nu.startswith(("http://", "https://", "documents/", "ancestry/media/")):
                    errors.append(f"{pid}.news[{idx}] has invalid url scheme: {nu}")
                elif nu.startswith(("documents/", "ancestry/media/")) and not (data_dir / nu).exists():
                    errors.append(f"{pid}.news[{idx}] references missing local file: {nu}")
            if lv:
                for fld in ("title", "publication", "summary"):
                    val = str(nw.get(fld) or "")
                    for msg in check_living_pii_text(val, f"{pid}.news[{idx}].{fld}", rules):
                        errors.append(f"Privacy violation: living {msg} ({val!r})")

    # Guard against invalid URL schemes or broken local file paths in sources.json
    for sid, s in sources.items():
        if not isinstance(s, dict):
            errors.append(f"Source {sid} must be a dict")
            continue
        u = (s.get("url") or "").strip()
        if u:
            if "private_archive" in u.lower():
                errors.append(f"Source {sid} url references private_archive: {u}")
            elif not u.startswith(("http://", "https://", "documents/", "ancestry/")):
                errors.append(f"Source {sid} has disallowed url scheme: {u}")
            elif u.startswith(("documents/", "ancestry/")):
                if ".." in pathlib.PurePosixPath(u).parts or not (data_dir / u).exists():
                    errors.append(f"Broken or unsafe local source path: {sid} -> {u}")
        if "local_file" in s and s["local_file"] is not None:
            lf = str(s["local_file"]).strip() if isinstance(s["local_file"], str) else ""
            if not lf:
                errors.append(f"Source {sid} local_file must be a non-empty string")
            elif "private_archive" in lf.lower():
                errors.append(f"Source {sid} local_file references private_archive: {lf}")
            elif ".." in pathlib.PurePosixPath(lf).parts or not (data_dir / lf).is_file():
                errors.append(f"Broken or unsafe source local_file: {sid} -> {lf}")

    # Guard key engine features against accidental reversion
    explorer_src = (ENGINE_ROOT / "explorer.py").read_text(encoding="utf-8")
    for needle, desc in [
        ("Also recorded as", "explorer.py alias-name ('Also recorded as') display"),
        ("Career &amp; Work", "explorer.py Career & Work display"),
        ("In the News", "explorer.py In the News display"),
        ("tag(c.confidence)", "explorer.py career confidence tag rendering"),
        ("tag(w.confidence)", "explorer.py news confidence tag rendering"),
        (".career-src", "explorer.py career source citation rendering"),
        (".news-src", "explorer.py news source citation rendering"),
        ("other_names", "explorer.py other_names extraction"),
        ("def exact_date", "explorer.py exact_date helper"),
        ("^documents\\/", "explorer.py local documents/ record handling"),
        ("local_file", "explorer.py local_file first-class handling"),
        ("lb-ext", "explorer.py lightbox external archive link"),
        ("D.TH", "explorer.py thumbnail manifest (D.TH)"),
        ("const th=", "explorer.py thumbnail helper (th)"),
    ]:
        if needle not in explorer_src:
            errors.append(f"Regression detected: missing {desc} ({needle!r})")

    # Guard thumbs/ against leaking private_archive or shows_child / under13 photos
    thumbs_dir = data_dir / "thumbs"
    if thumbs_dir.is_dir():
        for tf in thumbs_dir.rglob("*"):
            if tf.is_file() and "private_archive" in tf.relative_to(data_dir).as_posix().lower():
                errors.append(f"Privacy violation: thumbnail leaks private_archive file: {tf.relative_to(data_dir).as_posix()}")
        kid_ids = {p["id"] for p in people if is_child_person(p)}
        adult_photos = {p["photo"].strip() for p in people if p.get("photo") and p.get("id") not in kid_ids}
        child_assets = {p["photo"].strip() for p in people if p.get("id") in kid_ids and p.get("photo")}
        for s in sources.values():
            if isinstance(s, dict) and s.get("shows_child"):
                for key in ("url", "local_file"):
                    val = s.get(key)
                    if isinstance(val, str) and val.strip():
                        child_assets.add(val.strip())
        child_assets -= adult_photos
        for asset in sorted(child_assets):
            thumb_rel = "thumbs/" + re.sub(r"\.[^.]+$", ".jpg", asset)
            if (data_dir / thumb_rel).is_file():
                errors.append(f"Privacy violation: thumbnail exists for child/shows_child photo: {thumb_rel}")

    privacy_src = (ENGINE_ROOT / "privacy_rules.py").read_text(encoding="utf-8")
    if '"Washington": "Washington"' not in privacy_src:
        errors.append("Regression detected: privacy_rules.py missing 50-state US_ST allowlist")

    build_src = (ENGINE_ROOT / "build.py").read_text(encoding="utf-8")
    for needle, desc in [
        ("other_names", "build.py other_names rendering"),
        ("careers", "build.py careers rendering"),
        ("In the News:", "build.py news rendering"),
        ("_is_child", "build.py _is_child suppression/validation"),
        ("local_file", "build.py local_file rendering"),
    ]:
        if needle not in build_src:
            errors.append(f"Regression detected: missing {desc} ({needle!r})")

    # Guard against tracked __pycache__ artifacts
    try:
        tracked = subprocess.check_output(["git", "ls-files"], cwd=data_dir, text=True).splitlines()
        bad = [f for f in tracked if "__pycache__/" in f or f.endswith(".pyc")]
        if bad:
            errors.append(f"Compiled Python files must not be tracked in git: {bad}")
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass

    return people, sources


def check_against_base(data_dir: pathlib.Path, base_ref: str, people: list, sources: dict, errors: list[str]):
    try:
        repo_root = pathlib.Path(
            subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=data_dir, text=True).strip()
        ).resolve()
        rel_prefix = data_dir.resolve().relative_to(repo_root).as_posix()
        rel = lambda name: name if rel_prefix == "." else f"{rel_prefix}/{name}"
        base_people = git_show_json(repo_root, base_ref, rel("people.json"))
        base_sources = git_show_json(repo_root, base_ref, rel("sources.json"))
    except (subprocess.CalledProcessError, ValueError) as e:
        errors.append(f"Could not read base ref {base_ref!r}: {e}")
        return

    cur_p = {p["id"]: p for p in people}
    base_p = {p["id"]: p for p in base_people}

    dropped_people = sorted(set(base_p) - set(cur_p))
    if dropped_people:
        errors.append(
            f"People dropped compared to {base_ref}: "
            + ", ".join(f"{pid} ({base_p[pid].get('name')})" for pid in dropped_people)
        )

    dropped_sources = sorted(set(base_sources) - set(sources))
    if dropped_sources:
        errors.append(f"Sources dropped compared to {base_ref}: {', '.join(dropped_sources)}")

    def _local_asset(src_obj) -> str:
        if not isinstance(src_obj, dict):
            return ""
        lf = src_obj.get("local_file")
        if isinstance(lf, str) and lf.strip():
            return lf.strip()
        u = src_obj.get("url")
        if isinstance(u, str) and u.strip().startswith(("documents/", "ancestry/media/")):
            return u.strip()
        return ""

    for sid, bs in base_sources.items():
        base_local = _local_asset(bs)
        if base_local and sid in sources:
            cur_local = _local_asset(sources[sid])
            if not cur_local:
                errors.append(f"Source {sid} local asset ({base_local}) was dropped compared to {base_ref}")

    for pid, bp in base_p.items():
        cp = cur_p.get(pid)
        if not cp:
            continue
        base_on = bp.get("other_names") or []
        cur_on = cp.get("other_names") or []
        if base_on and not cur_on:
            errors.append(f"{pid}: all {len(base_on)} other_names (aliases) were wiped compared to {base_ref}")

        base_confirmed = {r["id"] for r in bp.get("parents", []) if r.get("status") == "confirmed"}
        cur_parents = {r["id"]: r.get("status") for r in cp.get("parents", [])}
        for par_id in sorted(base_confirmed):
            if par_id not in cur_parents:
                errors.append(f"{pid}: confirmed parent {par_id} was removed compared to {base_ref}")

    try:
        docs_prefix = rel("documents")
        base_docs = git_ls_tree(repo_root, base_ref, docs_prefix)
        for doc in sorted(base_docs):
            if not (repo_root / doc).exists():
                errors.append(f"Document deleted compared to {base_ref}: {doc}")
    except subprocess.CalledProcessError:
        pass


def main():
    parser = argparse.ArgumentParser(description="Validate family-tree data and prevent accidental overwrites.")
    parser.add_argument("--data", default=".", help="Directory containing people.json and sources.json")
    parser.add_argument("--base", help="Git ref to compare against (e.g. origin/main) for monotonic anti-overwrite checks")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data).resolve()
    errors: list[str] = []
    people, sources = check_current_tree(data_dir, errors)
    if args.base and people and sources:
        check_against_base(data_dir, args.base, people, sources, errors)

    if errors:
        print("INTEGRITY CHECK FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    extra = f" (verified against {args.base})" if args.base else ""
    print(f"INTEGRITY CHECK PASSED: {len(people)} people, {len(sources)} sources{extra}")


if __name__ == "__main__":
    main()
