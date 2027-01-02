#!/usr/bin/env python3
"""Integrity & anti-overwrite guard for family-tree data repositories.

Usage:
  python3 check_integrity.py [--data DIR]                    # validate current working tree
  python3 check_integrity.py [--data DIR] --base origin/main # also fail if people/sources/aliases/docs were dropped vs base
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from geocoder import audit_birthplaces
import heritage
from integrity_bio import check_bio_and_chronology
from integrity_html import verify_html_and_exports
from media_safety import check_magic_bytes, has_gps_metadata
from migrations import validate_person_migrations
from privacy_rules import (
    CONFIDENCE_VALUES,
    MONTH_DAY_RE,
    MONTH_RE,
    NUMERIC_DOB_RE,
    check_living_pii_text,
    extract_year,
    is_child_person,
    is_living_privacy,
    is_private_site_source,
    load_site_and_rules,
    spanish_enabled,
    validate_living_career_place,
)


_EXT_RE = re.compile(r"\.[^.]+$")
_IMG_EXTS = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})
_FS_IMAGE_ARK_RE = re.compile(r"familysearch\.org/ark:/61903/3:1:", re.I)
_VALID_STATUSES = frozenset(CONFIDENCE_VALUES)
_MIL_ROLE_RE = re.compile(
    r"\b(merchant marine|u\.s\.\s*(army|navy|marine corps|air force|coast guard|military)|"
    r"united states\s*(army|navy|marine corps|air force)|prussian army|"
    r"army air forces|army transport service|tank crewman|infantryman|soldier|soldato|"
    r"veteran|private first class|staff sergeant|garde du corps|military draftee)\b",
    re.I,
)
_MIL_NOTES_RE = re.compile(
    r"\b(u\.s\.\s*(army|navy|marine corps|merchant marine|air force)\s+(veteran|service)|"
    r"(army|navy|marine corps|wwii|wwi)\s+veteran|"
    r"served in the u\.s\.\s*(army|navy|marine corps|merchant marine|air force))\b",
    re.I,
)


def _fold_text(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", s or "") if unicodedata.category(ch) != "Mn").lower()


def _read_explorer_bundle() -> str:
    parts = [(ENGINE_ROOT / "explorer.py").read_text(encoding="utf-8")]
    web_dir = ENGINE_ROOT / "web"
    if web_dir.is_dir():
        for name in ("styles.css", "body.html"):
            p = web_dir / name
            if p.is_file():
                parts.append(p.read_text(encoding="utf-8"))
        js_dir = web_dir / "js"
        if js_dir.is_dir():
            for p in sorted(js_dir.glob("*.js")):
                parts.append(p.read_text(encoding="utf-8"))
    return "\n".join(parts)


def _load_explorer_career_classifier():
    src = _read_explorer_bundle()
    m = re.search(r"const CAREER_CATS=\[(.*?)\n\];", src, re.S)
    if not m:
        return None
    cat_map: dict[str, re.Pattern | None] = {}
    for line in m.group(1).splitlines():
        mm = re.search(r"\['(\w+)',.*?,/(.+)/i\]", line)
        if mm:
            cat_map[mm.group(1)] = re.compile(mm.group(2), re.I)
        elif "'other'" in line:
            cat_map["other"] = None
    om = re.search(r"const CAREER_CLASSIFY_ORDER=\[(.*?)\]", src)
    if om:
        order = re.findall(r"'(\w+)'", om.group(1))
    else:
        order = [k for k in cat_map if k != "other"]

    def classify(c: dict) -> str:
        if not isinstance(c, dict):
            return "other"
        if c.get("category") and c["category"] in cat_map:
            return c["category"]
        role = _fold_text(c.get("role", ""))
        org = _fold_text(c.get("org", ""))
        summ = _fold_text(c.get("summary", ""))
        for k in order:
            rx = cat_map.get(k)
            if rx and role and rx.search(role):
                return k
        ro = (role + " " + org).strip()
        for k in order:
            rx = cat_map.get(k)
            if rx and ro and rx.search(ro):
                return k
        for k in order:
            rx = cat_map.get(k)
            if rx and summ and rx.search(summ):
                return k
        return "other"

    return classify


def _check_career_classifications(people: list, errors: list[str]) -> None:
    classify = _load_explorer_career_classifier()
    if classify is None:
        errors.append("Regression detected: explorer.py missing CAREER_CATS definition")
        return

    for p in people:
        pid = p.get("id", "?")
        careers = p.get("careers") or []
        classified = []
        for idx, c in enumerate(careers):
            if not isinstance(c, dict):
                continue
            cat = classify(c)
            classified.append(cat)
            role = str(c.get("role") or "")
            if _MIL_ROLE_RE.search(role) and cat != "military":
                errors.append(
                    f"Career classification bug: {pid}.careers[{idx}] ({role!r}) classified as {cat!r} instead of 'military'"
                )

        # Ensure deceased people with confirmed active-duty military service in notes also have a military career entry
        if not p.get("living") and not p.get("under13"):
            own_mil = False
            for note in (p.get("notes") or []):
                ns = str(note)
                low = ns.lower()
                if any(skip in low for skip in ("other children", "did not serve", "veteran = 'no'", 'veteran = "no"')):
                    continue
                if _MIL_NOTES_RE.search(ns):
                    own_mil = True
                    break
            if own_mil and "military" not in classified:
                errors.append(
                    f"Military career missing from structured careers[]: {pid} ({p.get('name')}) has active-duty military service in notes but no career entry classifying as 'military'"
                )


def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def git_show_json_batch(repo_root: pathlib.Path, ref: str, relpaths: list[str]) -> dict[str, object]:
    """Fetch multiple JSON blobs from git in a single subprocess via git cat-file --batch."""
    specs = "".join(f"{ref}:{rp}\n" for rp in relpaths).encode("utf-8")
    proc = subprocess.run(
        ["git", "cat-file", "--batch"],
        input=specs,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=repo_root,
        check=True,
    )
    buf = proc.stdout
    pos = 0
    results: dict[str, object] = {}
    for rp in relpaths:
        nl = buf.index(b"\n", pos)
        header = buf[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        parts = header.split()
        if len(parts) >= 2 and parts[1] == "missing":
            raise subprocess.CalledProcessError(128, ["git", "cat-file", "--batch"], output=f"{ref}:{rp} missing")
        size = int(parts[2])
        payload = buf[pos : pos + size]
        pos += size + 1  # trailing newline after object body
        results[rp] = json.loads(payload.decode("utf-8"))
    return results


def git_ls_tree(repo_root: pathlib.Path, ref: str, prefix: str = ""):
    cmd = ["git", "ls-tree", "-r", "--name-only", ref]
    if prefix:
        cmd.append(prefix)
    out = subprocess.check_output(cmd, cwd=repo_root, text=True)
    return set(out.splitlines())


_MANIFEST_RELPATHS = (
    "documents/external_manifest.json",
    "documents/findagrave_manifest.json",
    "documents/familysearch_manifest.json",
)
_MEMORIAL_PHOTO_RE = re.compile(
    r"memorial|headstone|gravestone|burial|grave|find a grave|in memoriam|prayer card",
    re.I,
)
_DATE_SKIP_RE = re.compile(r"modern view|today|undated|unknown", re.I)
_DECADE_RANGE_RE = re.compile(r"\b((?:1[5-9]|20)\d0)s\s*[-–]\s*((?:1[5-9]|20)\d0)s\b")
_YEAR_RANGE_RE = re.compile(r"\b((?:1[5-9]|20)\d\d)\s*[-–]\s*((?:1[5-9]|20)\d\d)\b")
_DECADE_RE = re.compile(r"\b((?:1[5-9]|20)\d0)s\b")
_SINGLE_YEAR_RE = re.compile(r"\b((?:1[5-9]|20)\d\d)\b")
_APPROX_DATE_RE = re.compile(r"\b(?:c\.|ca\.|circa|approx\.?)\b|~", re.I)


def _parse_manifest_date_range(date_str: str | None) -> tuple[int, int] | None:
    if not date_str:
        return None
    s = str(date_str).strip()
    if not s or _DATE_SKIP_RE.search(s):
        return None
    m = _DECADE_RANGE_RE.search(s)
    if m:
        return int(m.group(1)), int(m.group(2)) + 9
    m = _YEAR_RANGE_RE.search(s)
    if m and int(m.group(2)) >= int(m.group(1)):
        return int(m.group(1)), int(m.group(2))
    m = _DECADE_RE.search(s)
    if m:
        return int(m.group(1)), int(m.group(1)) + 9
    m = _SINGLE_YEAR_RE.search(s)
    if m:
        y = int(m.group(1))
        if _APPROX_DATE_RE.search(s):
            return y - 3, y + 3
        return y, y
    return None


def _check_media_and_annotations(
    data_dir: pathlib.Path,
    site: dict,
    rules: dict,
    by_id: dict[str, dict],
    errors: list[str],
) -> None:
    es_on = spanish_enabled(site)
    checked_media_files: set[pathlib.Path] = set()

    # 1, 2, 4. Manifest checks: duplicates, SHA-256 dups (Find a Grave), impossible person-dates, completeness
    for rel in _MANIFEST_RELPATHS:
        mf_path = data_dir / rel
        if not mf_path.is_file():
            continue
        items = load_json(mf_path)
        if not isinstance(items, list):
            errors.append(f"{rel} must be a list")
            continue

        seen_paths: dict[str, int] = {}
        fg_hashes: dict[str, str] = {}
        is_fg = rel.endswith("findagrave_manifest.json")

        for idx, it in enumerate(items):
            if not isinstance(it, dict):
                errors.append(f"{rel}[{idx}] must be a dict")
                continue
            lp = str(it.get("local_path") or "").strip()
            if lp:
                if lp in seen_paths:
                    errors.append(
                        f"Duplicate manifest entry in {rel}: local_path={lp!r} appears at indices {seen_paths[lp]} and {idx}"
                    )
                else:
                    seen_paths[lp] = idx
                fp = data_dir / lp
                if fp.is_file():
                    resolved_fp = fp.resolve()
                    if resolved_fp not in checked_media_files:
                        checked_media_files.add(resolved_fp)
                        mb_err = check_magic_bytes(fp)
                        if mb_err:
                            errors.append(f"Invalid media file in {rel} ({lp}): {mb_err}")
                        else:
                            gps_err = has_gps_metadata(fp)
                            if gps_err:
                                errors.append(
                                    f"Privacy violation in {rel} ({lp}): {gps_err} (strip EXIF/XMP GPS metadata before committing)"
                                )
                if is_fg and fp.is_file():
                    digest = hashlib.sha256(fp.read_bytes()).hexdigest()
                    if digest in fg_hashes:
                        errors.append(
                            f"Duplicate Find a Grave image bytes (SHA-256) in {rel}: {fg_hashes[digest]!r} and {lp!r}"
                        )
                    else:
                        fg_hashes[digest] = lp

            # Impossible person-date tags (skip documents/places/ historical/modern town views)
            if not lp.startswith("documents/places/"):
                dr = _parse_manifest_date_range(it.get("date"))
                if dr:
                    dmin, dmax = dr
                    kind = str(it.get("kind") or "doc").strip()
                    title_s = str(it.get("title") or "")
                    src_lbl_s = str(it.get("source_label") or "")
                    is_memorial = bool(_MEMORIAL_PHOTO_RE.search(f"{title_s} {src_lbl_s} {lp}"))
                    for pid in (it.get("person_ids") or []):
                        p = by_id.get(pid)
                        if not p:
                            continue
                        by = extract_year(p.get("born"))
                        dy = extract_year(p.get("died"))
                        if by is not None and by > dmax:
                            errors.append(
                                f"Impossible person-date tag in {rel} ({lp}): {pid} born {p.get('born')!r} is after date {it.get('date')!r}"
                            )
                        if kind == "photo" and not is_memorial and dy is not None and dy < dmin - 1:
                            errors.append(
                                f"Impossible person-date tag in {rel} ({lp}): {pid} died {p.get('died')!r} is >1 year before photo date {it.get('date')!r}"
                            )

            # Manifest metadata completeness (when spanish_enabled)
            if es_on:
                if not str(it.get("title_es") or "").strip():
                    errors.append(f"Manifest completeness error in {rel} ({lp or idx}): missing title_es")
                if not str(it.get("source_label") or "").strip():
                    errors.append(f"Manifest completeness error in {rel} ({lp or idx}): missing source_label")
                if lp.startswith("documents/places/"):
                    pl = str(it.get("place") or "").strip()
                    if not pl or "," not in pl:
                        errors.append(
                            f"Manifest completeness error in {rel} ({lp}): place photo missing explicit 'locality, country' place ({pl!r})"
                        )
                    if not str(it.get("medium") or "").strip():
                        errors.append(f"Manifest completeness error in {rel} ({lp}): place photo missing medium")
                t_lp = (str(it.get("title") or "") + " " + lp).lower()
                if ("headstone" in t_lp or "gravestone" in t_lp) and "memorial portrait" not in t_lp:
                    if it.get("kind") != "headstone":
                        errors.append(
                            f"Manifest completeness error in {rel} ({lp}): headstone/gravestone item has kind={it.get('kind')!r} instead of 'headstone'"
                        )

    # 3. documents/annotations.json checks
    ann_path = data_dir / "documents" / "annotations.json"
    if ann_path.is_file():
        anns = load_json(ann_path)
        if not isinstance(anns, dict):
            errors.append("documents/annotations.json must be a dict")
            return
        for key, ann in anns.items():
            if not isinstance(ann, dict):
                errors.append(f"documents/annotations.json[{key!r}] must be a dict")
                continue
            for req_fld in ("date", "archive", "lang"):
                if not str(ann.get(req_fld) or "").strip():
                    errors.append(f"Annotation schema error in {key}: missing required field {req_fld!r}")
            lang = str(ann.get("lang") or "").strip()
            if len(lang) == 2 and lang.isalpha():
                errors.append(
                    f"Annotation schema error in {key}: non-canonical 2-letter lang {lang!r} (use full language name e.g. 'Italian', 'Spanish', 'English')"
                )
            for bi_fld in ("title", "summary"):
                val = ann.get(bi_fld)
                if not isinstance(val, dict) or not str(val.get("en") or "").strip():
                    errors.append(f"Annotation schema error in {key}: missing {bi_fld}.en")
                elif es_on and not str(val.get("es") or "").strip():
                    errors.append(f"Annotation schema error in {key}: missing {bi_fld}.es")

            for pid in (ann.get("people") or []):
                p = by_id.get(pid)
                if p and (is_living_privacy(p, rules) or is_child_person(p)):
                    errors.append(f"Privacy violation in documents/annotations.json ({key}): living/under-13 person {pid!r} leaked in people[]")

            for cidx, co in enumerate(ann.get("callouts") or []):
                if not isinstance(co, dict):
                    continue
                for cpid in ([co.get("person")] if isinstance(co.get("person"), str) and co.get("person") else []) + list(co.get("people") or []):
                    p = by_id.get(cpid)
                    if p and (is_living_privacy(p, rules) or is_child_person(p)):
                        errors.append(
                            f"Privacy violation in documents/annotations.json ({key}): living/under-13 person {cpid!r} leaked in callouts[{cidx}]"
                        )
                box = co.get("box")
                if box is not None:
                    if (
                        not isinstance(box, list)
                        or len(box) != 4
                        or not all(isinstance(v, (int, float)) for v in box)
                    ):
                        errors.append(f"Annotation schema error in {key}: callouts[{cidx}].box malformed ({box!r})")
                    else:
                        x, y, w, h = [float(v) for v in box]
                        if x < 0 or y < 0 or w < 0 or h < 0 or x > 1 or y > 1 or x + w > 1.001 or y + h > 1.001:
                            errors.append(
                                f"Annotation schema error in {key}: callouts[{cidx}].box out of [0, 1] range ({box!r})"
                            )

    # 4. Binary safety scan on all local media files in documents/ and photos/ (magic bytes + EXIF/XMP GPS)
    for media_sub in ("documents", "photos"):
        mdir = data_dir / media_sub
        if not mdir.is_dir():
            continue
        for fp in sorted(mdir.rglob("*")):
            if not fp.is_file():
                continue
            ext = fp.suffix.lower()
            if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".pdf", ".tif", ".tiff", ".jp2"):
                continue
            resolved_fp = fp.resolve()
            if resolved_fp in checked_media_files:
                continue
            checked_media_files.add(resolved_fp)
            rel_fp = fp.relative_to(data_dir).as_posix()
            mb_err = check_magic_bytes(fp)
            if mb_err:
                errors.append(f"Invalid media file ({rel_fp}): {mb_err}")
                continue
            gps_err = has_gps_metadata(fp)
            if gps_err:
                errors.append(
                    f"Privacy violation ({rel_fp}): {gps_err} (strip EXIF/XMP GPS metadata before committing)"
                )


_LEDGER_REFUSAL_RE = re.compile(
    r"\b(?:403\s*forbidden|http\s*403|http\s*405|http\s*429|http\s*503|too many requests|"
    r"cloudflare|turnstile|anubis|captcha|recaptcha|bot[- ]verif\w*|access denied|login wall|paywall|bot block|rate[- ]limit(?:ed)?)\b",
    re.I,
)
_LEDGER_REFUSAL_STATUS_RE = re.compile(r"(?:refus|block|timeout|offline|unfinish|partial|error|403|429)", re.I)
_LEDGER_OVERBROAD_EXHAUSTION_RE = re.compile(
    r"\b(?:all\s+(?:online\s+)?(?:options|sources|archives|records)\s+(?:are\s+)?exhausted|"
    r"exhausted\s+all\s+(?:online\s+)?(?:options|sources|archives|records)|"
    r"no\s+other\s+(?:online\s+)?(?:sources|archives|options)\s+exist|"
    r"nothing\s+(?:else\s+)?exists\s+online)\b",
    re.I,
)
_LEDGER_GENERIC_ARCHIVE_RE = re.compile(r"^(?:all|online|web|internet|all\s+online\s+(?:sources|archives)|general\s+web)$", re.I)


def _check_research_ledger(data_dir: pathlib.Path, errors: list[str], warnings: list[str]) -> None:
    """Validate research_ledger.json: ensure refusals aren't 'not_found' and exhaustion stays collection-scoped."""
    lp = data_dir / "research_ledger.json"
    if not lp.is_file():
        return
    try:
        led = load_json(lp)
    except Exception as exc:
        errors.append(f"Invalid research_ledger.json: {exc}")
        return
    if not isinstance(led, dict):
        errors.append("research_ledger.json must be a JSON object")
        return

    for section in ("negative_archives", "exhausted_searches"):
        items = led.get(section)
        if not isinstance(items, list):
            continue
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            st = str(item.get("status") or "").strip().lower()
            arch = str(item.get("archive") or "").strip()
            blob = " ".join(
                str(item.get(k) or "") for k in ("result", "reason", "notes", "summary", "error", "gap_or_next")
            )
            if _LEDGER_REFUSAL_RE.search(blob):
                if st == "not_found":
                    errors.append(
                        f"research_ledger.json {section}[{idx}]: archive refusal/block (CAPTCHA/403/429/login wall) cannot be logged with status='not_found'; use status='refused' or 'unfinished'"
                    )
                elif not _LEDGER_REFUSAL_STATUS_RE.search(st):
                    warnings.append(
                        f"research_ledger.json {section}[{idx}]: looks like an archive block/refusal; set status='refused' (refused != not found)"
                    )
            if _LEDGER_OVERBROAD_EXHAUSTION_RE.search(blob) or (arch and _LEDGER_GENERIC_ARCHIVE_RE.match(arch)):
                warnings.append(
                    f"research_ledger.json {section}[{idx}]: overbroad exhaustion claim ({arch or 'generic'}); scope exhaustion to a specific collection/volume/year range and list unexplored_channels (run `research.py discover`)"
                )


def check_current_tree(
    data_dir: pathlib.Path,
    errors: list[str],
    warnings: list[str] | None = None,
    infos: list[str] | None = None,
    strict_geo: bool = False,
):
    if warnings is None:
        warnings = []
    site, rules = load_site_and_rules(data_dir)
    people = load_json(data_dir / "people.json")
    sources = load_json(data_dir / "sources.json")

    if not isinstance(people, list) or len(people) == 0:
        errors.append("people.json must be a non-empty list")
        return people, sources
    if not isinstance(sources, dict) or len(sources) == 0:
        errors.append("sources.json must be a non-empty dict")
        return people, sources

    by_id: dict[str, dict] = {}
    spouse_sets: dict[str, set[str]] = {}
    sibling_sets: dict[str, set[str]] = {}
    for p in people:
        pid = p.get("id")
        if not pid:
            errors.append(f"Person missing id: {p}")
            continue
        if pid in by_id:
            errors.append(f"Duplicate person id: {pid}")
        by_id[pid] = p
        spouses = p.get("spouses")
        if spouses:
            spouse_sets[pid] = {x["id"] for x in spouses}
        siblings = p.get("siblings")
        if siblings:
            sibling_sets[pid] = set(siblings)

    private_src_cache: dict[str, bool] = {}

    def _is_private_src(src_id: str) -> bool:
        cached = private_src_cache.get(src_id)
        if cached is not None:
            return cached
        sdata = sources[src_id]
        res = (
            is_private_site_source(src_id, sdata.get("title", ""), rules)
            or "private_archive" in (sdata.get("url", "") + sdata.get("local_file", "")).lower()
        )
        private_src_cache[src_id] = res
        return res

    data_dir_str = str(data_dir)
    exists_cache: dict[str, bool] = {}
    isfile_cache: dict[str, bool] = {}

    def _local_exists(rel_path: str) -> bool:
        cached = exists_cache.get(rel_path)
        if cached is not None:
            return cached
        res = os.path.exists(os.path.join(data_dir_str, rel_path))
        exists_cache[rel_path] = res
        return res

    def _local_isfile(rel_path: str) -> bool:
        cached = isfile_cache.get(rel_path)
        if cached is not None:
            return cached
        res = os.path.isfile(os.path.join(data_dir_str, rel_path))
        isfile_cache[rel_path] = res
        return res

    kid_ids: set[str] = set()

    for sid, sdata in sources.items():
        errors.extend(heritage.validate_source(sid, sdata))
        if sdata.get("type") == "oral_testimony" and sdata.get("informant"):
            errors.extend(check_living_pii_text(str(sdata["informant"]), f"source {sid}.informant", rules))
    for pid in heritage.parent_cycles(people):
        errors.append(f"{pid}: is recorded as their own ancestor (parent cycle)")

    for p in people:
        pid = p["id"]
        errors.extend(heritage.validate_person(p))
        if is_living_privacy(p, rules):
            published = [n["t"] for n in [heritage.native_name(p)] if n]
            published += [value for _, value in heritage.house_names(p)]
            for value in published:
                errors.extend(check_living_pii_text(value, f"{pid} naming fields", rules))
        if p.get("sex") not in (None, "f", "m"):
            errors.append(f'{pid}: sex must be "f" or "m" when set')
        for rel_field in ("parents", "spouses"):
            rels = p.get(rel_field)
            if rels:
                for rel in rels:
                    rid = rel["id"]
                    if rid not in by_id:
                        errors.append(f"{pid}.{rel_field} references unknown id: {rid}")
                    if rel.get("status") not in _VALID_STATUSES:
                        errors.append(f"{pid}.{rel_field}({rid}) has invalid status: {rel.get('status')}")
        siblings = p.get("siblings")
        if siblings:
            for sib in siblings:
                if sib not in by_id:
                    errors.append(f"{pid}.siblings references unknown id: {sib}")
        for sid in p.get("sources", ()):
            if sid not in sources:
                errors.append(f"{pid}.sources references unknown source id: {sid}")
        other_names = p.get("other_names")
        if other_names:
            for on in other_names:
                if not isinstance(on, dict) or not on.get("name"):
                    errors.append(f"{pid}.other_names has malformed entry: {on}")
        spouses = p.get("spouses")
        if spouses:
            for rel in spouses:
                rid = rel["id"]
                if rid in by_id:
                    other_sp = spouse_sets.get(rid)
                    if not other_sp or pid not in other_sp:
                        errors.append(f"Asymmetric spouse link: {pid} -> {rid} (run `python3 research.py fix-links`)")
        if siblings:
            for sib in siblings:
                if sib in by_id:
                    other_sib = sibling_sets.get(sib)
                    if not other_sib or pid not in other_sib:
                        errors.append(f"Asymmetric sibling link: {pid} -> {sib} (run `python3 research.py fix-links`)")
        born = p.get("born", "")
        lv = is_living_privacy(p, rules)
        if lv and born and (
            MONTH_DAY_RE.search(born)
            or NUMERIC_DOB_RE.search(born)
            or MONTH_RE.search(born)
            or re.search(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日", born)
        ):
            errors.append(f"Privacy violation: living person {pid} has exact month/day DOB ({born!r})")
        # Anti-hallucination signal: warn when a deceased ancestor at gen >= 3 has confirmed parents
        # backed only by uncited placeholder/seed sources (never warns on oral_testimony or cited URLs/files).
        if not p.get("living") and (p.get("gen") or 0) >= 3 and any(r.get("status") == "confirmed" for r in p.get("parents", ())):
            p_srcs = [sources[sid] for sid in p.get("sources", ()) if isinstance(sources.get(sid), dict)]
            has_evidence = any(
                (s.get("url") or "").strip()
                or (s.get("local_file") or "").strip()
                or s.get("type") == "oral_testimony"
                for s in p_srcs
            )
            if p_srcs and not has_evidence:
                warnings.append(
                    f"Uncited deep lineage: {pid} (gen {p.get('gen')}) has confirmed parents backed only by "
                    f"seed/uncited source(s) (add a URL, local_file, or type='oral_testimony')"
                )
        if p.get("under13"):
            for forbidden in ("born", "birthplace", "died", "buried", "careers", "education", "news", "migrations"):
                if p.get(forbidden):
                    errors.append(f"Privacy violation: under13 person {pid} has forbidden field {forbidden}={p[forbidden]!r}")
        ch = is_child_person(p)
        if ch:
            kid_ids.add(pid)
        careers = p.get("careers")
        education = p.get("education")
        news = p.get("news")
        if ch and (careers or education or news):
            errors.append(f"Privacy violation: child/under13 person {pid} cannot have careers, education, or news")
        lv = is_living_privacy(p, rules)
        if careers:
            for idx, c in enumerate(careers):
                if not isinstance(c, dict) or not str(c.get("role") or "").strip():
                    errors.append(f"{pid}.careers[{idx}] has malformed entry: {c}")
                    continue
                if c.get("confidence") not in _VALID_STATUSES:
                    errors.append(f"{pid}.careers[{idx}] has invalid confidence: {c.get('confidence')!r}")
                src = c.get("source")
                if not src or not isinstance(src, str):
                    errors.append(f"{pid}.careers[{idx}] missing required source")
                elif src not in sources:
                    errors.append(f"{pid}.careers[{idx}] references unknown source: {src}")
                elif _is_private_src(src):
                    errors.append(f"{pid}.careers[{idx}] cites private source: {src}")
                if lv:
                    pl = (c.get("place") or "").strip()
                    if pl and not validate_living_career_place(pl, rules):
                        errors.append(f"Privacy violation: living {pid}.careers[{idx}].place={pl!r} must be State/Region, Country or bare Country")
                    for fld in ("role", "org", "place", "summary"):
                        val = c.get(fld)
                        if val:
                            val_s = str(val)
                            for msg in check_living_pii_text(val_s, f"{pid}.careers[{idx}].{fld}", rules):
                                errors.append(f"Privacy violation: living {msg} ({val_s!r})")
        if education:
            for idx, ed in enumerate(education):
                if not isinstance(ed, dict) or not str(ed.get("school") or "").strip():
                    errors.append(f"{pid}.education[{idx}] has malformed entry: {ed}")
                    continue
                if ed.get("confidence") not in _VALID_STATUSES:
                    errors.append(f"{pid}.education[{idx}] has invalid confidence: {ed.get('confidence')!r}")
                src = ed.get("source")
                if not src or not isinstance(src, str):
                    errors.append(f"{pid}.education[{idx}] missing required source")
                elif src not in sources:
                    errors.append(f"{pid}.education[{idx}] references unknown source: {src}")
                elif _is_private_src(src):
                    errors.append(f"{pid}.education[{idx}] cites private source: {src}")
                if lv:
                    pl = (ed.get("place") or "").strip()
                    if pl and not validate_living_career_place(pl, rules):
                        errors.append(f"Privacy violation: living {pid}.education[{idx}].place={pl!r} must be State/Region, Country or bare Country")
                    for fld in ("school", "program", "place", "summary"):
                        val = ed.get(fld)
                        if val:
                            val_s = str(val)
                            for msg in check_living_pii_text(val_s, f"{pid}.education[{idx}].{fld}", rules):
                                errors.append(f"Privacy violation: living {msg} ({val_s!r})")
        errors.extend(validate_person_migrations(p, sources, rules))
        if news:
            for idx, nw in enumerate(news):
                if not isinstance(nw, dict) or not str(nw.get("title") or "").strip():
                    errors.append(f"{pid}.news[{idx}] has malformed entry: {nw}")
                    continue
                if nw.get("confidence") not in _VALID_STATUSES:
                    errors.append(f"{pid}.news[{idx}] has invalid confidence: {nw.get('confidence')!r}")
                src = nw.get("source")
                if not src or not isinstance(src, str):
                    errors.append(f"{pid}.news[{idx}] missing required source")
                elif src not in sources:
                    errors.append(f"{pid}.news[{idx}] references unknown source: {src}")
                elif _is_private_src(src):
                    errors.append(f"{pid}.news[{idx}] cites private source: {src}")
                nu = (nw.get("url") or "").strip()
                if nu:
                    if "private_archive" in nu.lower():
                        errors.append(f"{pid}.news[{idx}] url references private_archive: {nu}")
                    elif not nu.startswith(("http://", "https://", "documents/", "ancestry/media/")):
                        errors.append(f"{pid}.news[{idx}] has invalid url scheme: {nu}")
                    elif nu.startswith(("documents/", "ancestry/media/")) and not _local_exists(nu):
                        errors.append(f"{pid}.news[{idx}] references missing local file: {nu}")
                if lv:
                    for fld in ("title", "publication", "summary"):
                        val = nw.get(fld)
                        if val:
                            val_s = str(val)
                            for msg in check_living_pii_text(val_s, f"{pid}.news[{idx}].{fld}", rules):
                                errors.append(f"Privacy violation: living {msg} ({val_s!r})")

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
                if ".." in u.split("/") or not _local_exists(u):
                    errors.append(f"Broken or unsafe local source path: {sid} -> {u}")
        if "local_file" in s and s["local_file"] is not None:
            lf = s["local_file"].strip() if isinstance(s["local_file"], str) else ""
            if not lf:
                errors.append(f"Source {sid} local_file must be a non-empty string")
            elif "private_archive" in lf.lower():
                errors.append(f"Source {sid} local_file references private_archive: {lf}")
            elif ".." in lf.split("/") or not _local_isfile(lf):
                errors.append(f"Broken or unsafe source local_file: {sid} -> {lf}")

    # Guard against unmapped or country-fallback birthplaces in people.json.
    # Treated as a warning during local first-run builds unless --strict-geo or --base is set.
    geo_issues = audit_birthplaces(data_dir, rules)
    if strict_geo:
        errors.extend(geo_issues)
    else:
        warnings.extend(geo_issues)

    # Guard key engine features against accidental reversion
    explorer_src = _read_explorer_bundle()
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
    thumbs_dir = os.path.join(data_dir_str, "thumbs")
    if os.path.isdir(thumbs_dir):
        prefix_len = len(data_dir_str) + 1
        stack = [thumbs_dir]
        while stack:
            cur_dir = stack.pop()
            with os.scandir(cur_dir) as it:
                for entry in it:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        rel_posix = entry.path[prefix_len:].replace(os.sep, "/")
                        if "private_archive" in rel_posix.lower():
                            errors.append(f"Privacy violation: thumbnail leaks private_archive file: {rel_posix}")
        adult_photos: set[str] = set()
        child_assets: set[str] = set()
        for p in people:
            ph = p.get("photo")
            if ph:
                ph_s = ph.strip()
                if p.get("id") in kid_ids:
                    child_assets.add(ph_s)
                else:
                    adult_photos.add(ph_s)
        for s in sources.values():
            if isinstance(s, dict) and s.get("shows_child"):
                for key in ("url", "local_file"):
                    val = s.get(key)
                    if isinstance(val, str) and val.strip():
                        child_assets.add(val.strip())
        child_assets -= adult_photos
        for asset in sorted(child_assets):
            thumb_rel = "thumbs/" + _EXT_RE.sub(".jpg", asset)
            if os.path.isfile(os.path.join(data_dir_str, thumb_rel)):
                errors.append(f"Privacy violation: thumbnail exists for child/shows_child photo: {thumb_rel}")

        # Lightweight guard: warn if non-child local images are missing pre-generated thumbnails
        missing_thumbs: list[str] = []
        seen_img_assets: set[str] = set()
        for sid, s in sources.items():
            if not isinstance(s, dict) or s.get("shows_child") or _is_private_src(sid):
                continue
            for key in ("local_file", "url"):
                val = (s.get(key) or "").strip() if isinstance(s.get(key), str) else ""
                if (
                    val.startswith(("documents/", "ancestry/media/"))
                    and "private_archive" not in val.lower()
                    and val not in child_assets
                    and val not in seen_img_assets
                    and os.path.splitext(val)[1].lower() in _IMG_EXTS
                    and _local_isfile(val)
                ):
                    seen_img_assets.add(val)
                    thumb_rel = "thumbs/" + _EXT_RE.sub(".jpg", val)
                    if not os.path.isfile(os.path.join(data_dir_str, thumb_rel)):
                        missing_thumbs.append(val)
        for p in people:
            if p.get("id") in kid_ids:
                continue
            ph = (p.get("photo") or "").strip() if isinstance(p.get("photo"), str) else ""
            if (
                ph.startswith(("documents/", "ancestry/media/"))
                and "private_archive" not in ph.lower()
                and ph not in child_assets
                and ph not in seen_img_assets
                and os.path.splitext(ph)[1].lower() in _IMG_EXTS
                and _local_isfile(ph)
            ):
                seen_img_assets.add(ph)
                thumb_rel = "thumbs/" + _EXT_RE.sub(".jpg", ph)
                if not os.path.isfile(os.path.join(data_dir_str, thumb_rel)):
                    missing_thumbs.append(ph)
        if missing_thumbs:
            sample = ", ".join(missing_thumbs[:5])
            extra_n = f" (+{len(missing_thumbs) - 5} more)" if len(missing_thumbs) > 5 else ""
            warnings.append(
                f"Missing thumbs/ for {len(missing_thumbs)} local image(s): {sample}{extra_n} "
                f"(run `python3 engine/build_thumbs.py --data . --out .`)"
            )

    # Lightweight guard: warn on unarchived deceased-only FamilySearch 3:1: image ARKs
    sid_has_living: dict[str, bool] = {}
    for p in people:
        p_priv = is_living_privacy(p, rules) or (p.get("id") in kid_ids)
        for sid in p.get("sources", ()):
            if p_priv:
                sid_has_living[sid] = True
            else:
                sid_has_living.setdefault(sid, False)
    unarchived_fs_arks: list[str] = []
    for sid, s in sources.items():
        if not isinstance(s, dict):
            continue
        u = (s.get("url") or "").strip() if isinstance(s.get("url"), str) else ""
        lf = (s.get("local_file") or "").strip() if isinstance(s.get("local_file"), str) else ""
        if u and not lf and _FS_IMAGE_ARK_RE.search(u) and not sid_has_living.get(sid, False):
            unarchived_fs_arks.append(sid)
    if unarchived_fs_arks:
        sample = ", ".join(sorted(unarchived_fs_arks)[:8])
        extra_n = f" (+{len(unarchived_fs_arks) - 8} more)" if len(unarchived_fs_arks) > 8 else ""
        warnings.append(
            f"Unarchived deceased-only FamilySearch 3:1: ARK(s) without local_file ({len(unarchived_fs_arks)}): "
            f"{sample}{extra_n}"
        )

    privacy_src = (ENGINE_ROOT / "privacy_rules.py").read_text(encoding="utf-8")
    if '"Washington": "Washington"' not in privacy_src:
        errors.append("Regression detected: privacy_rules.py missing 50-state US_ST allowlist")

    build_src = (ENGINE_ROOT / "build.py").read_text(encoding="utf-8")
    for needle, desc in [
        ("other_names", "build.py other_names rendering"),
        ("careers", "build.py careers rendering"),
        ("education", "build.py education rendering"),
        ("In the News:", "build.py news rendering"),
        ("_is_child", "build.py _is_child suppression/validation"),
        ("local_file", "build.py local_file rendering"),
    ]:
        if needle not in build_src:
            errors.append(f"Regression detected: missing {desc} ({needle!r})")

    # Guard against career color-coding misclassifications & notes/careers military drift
    _check_career_classifications(people, errors)

    # Guard manifests & annotations against duplicates, impossible person-dates, privacy leaks, and missing metadata
    _check_media_and_annotations(data_dir, site, rules, by_id, errors)
    _check_research_ledger(data_dir, errors, warnings)

    # Biological, chronological, cycle, and pedigree-collapse sanity checks
    bio_errors, bio_warnings, bio_infos = check_bio_and_chronology(people, site, rules)
    errors.extend(bio_errors)
    warnings.extend(bio_warnings)
    if infos is not None:
        infos.extend(bio_infos)

    # Guard against tracked __pycache__ artifacts (targeted pathspec avoids listing all files)
    try:
        bad = subprocess.check_output(
            ["git", "ls-files", "--", "*__pycache__*", "*.pyc"],
            cwd=data_dir,
            stderr=subprocess.DEVNULL,
            text=True,
        ).splitlines()
        if bad:
            errors.append(f"Compiled Python files must not be tracked in git: {bad}")
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass

    # Optional pets.json validation
    pets_path = data_dir / "pets.json"
    if pets_path.exists():
        try:
            pets_raw = json.loads(pets_path.read_text(encoding="utf-8"))
        except Exception as e:
            errors.append(f"pets.json is not valid JSON: {e}")
            pets_raw = None
        if pets_raw is not None:
            if not isinstance(pets_raw, list):
                errors.append("pets.json must be a JSON array")
            else:
                seen_pet_ids = set()
                for idx, pet in enumerate(pets_raw):
                    if not isinstance(pet, dict):
                        errors.append(f"pets.json[{idx}] must be an object")
                        continue
                    pid = str(pet.get("id") or "").strip()
                    pname = str(pet.get("name") or "").strip()
                    if not pid:
                        errors.append(f"pets.json[{idx}] missing id")
                        continue
                    if pid in seen_pet_ids:
                        errors.append(f"Duplicate pet id in pets.json: {pid}")
                    seen_pet_ids.add(pid)
                    if not pname:
                        errors.append(f"pets.json[{pid}] missing name")
                    owners = pet.get("owners") or []
                    if not isinstance(owners, list):
                        errors.append(f"pets.json[{pid}].owners must be a list")
                        owners = []
                    any_living_owner = False
                    for oid in owners:
                        if oid not in by_id:
                            errors.append(f"pets.json[{pid}] references unknown owner '{oid}'")
                        else:
                            op = by_id[oid]
                            if is_child_person(op):
                                errors.append(f"pets.json[{pid}] must not list under-13 child '{oid}' as owner")
                            if is_living_privacy(op, rules):
                                any_living_owner = True
                    for sid in (pet.get("sources") or []):
                        if sid not in sources:
                            errors.append(f"pets.json[{pid}] references unknown source '{sid}'")
                    for fld in ("photo",):
                        val = str(pet.get(fld) or "").strip()
                        if val:
                            if ".." in val or not val.startswith(("documents/", "ancestry/media/")):
                                errors.append(f"pets.json[{pid}].{fld} invalid local path: {val}")
                            elif not (data_dir / val).exists():
                                errors.append(f"pets.json[{pid}].{fld} missing file: {val}")
                    for ph in (pet.get("photos") or []):
                        if isinstance(ph, dict) and ph.get("file"):
                            fval = str(ph["file"]).strip()
                            if ".." in fval or not fval.startswith(("documents/", "ancestry/media/")):
                                errors.append(f"pets.json[{pid}].photos invalid local path: {fval}")
                            elif not (data_dir / fval).exists():
                                errors.append(f"pets.json[{pid}].photos missing file: {fval}")
                    if any_living_owner:
                        for fld in ("place", "summary", "summary_es"):
                            val = str(pet.get(fld) or "").strip()
                            if val:
                                for msg in check_living_pii_text(val, f"pets.json[{pid}].{fld}", rules):
                                    errors.append(msg)
                        for fld in ("notes", "notes_es", "traits", "traits_es"):
                            for ni, nv in enumerate(pet.get(fld) or []):
                                for msg in check_living_pii_text(str(nv), f"pets.json[{pid}].{fld}[{ni}]", rules):
                                    errors.append(msg)

    return people, sources


def check_against_base(data_dir: pathlib.Path, base_ref: str, people: list, sources: dict, errors: list[str]):
    try:
        repo_root = pathlib.Path(
            subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=data_dir, text=True).strip()
        ).resolve()
        rel_prefix = data_dir.resolve().relative_to(repo_root).as_posix()
        rel = lambda name: name if rel_prefix == "." else f"{rel_prefix}/{name}"
        p_rel, s_rel = rel("people.json"), rel("sources.json")
        blobs = git_show_json_batch(repo_root, base_ref, [p_rel, s_rel])
        base_people = blobs[p_rel]
        base_sources = blobs[s_rel]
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

    # Optional monotonic guard for pets.json
    pets_rel = rel("pets.json")
    try:
        base_pets = git_show_json_batch(repo_root, base_ref, [pets_rel])[pets_rel]
    except (subprocess.CalledProcessError, ValueError, KeyError):
        base_pets = None
    if isinstance(base_pets, list) and base_pets:
        cur_pets_path = data_dir / "pets.json"
        if not cur_pets_path.exists():
            errors.append(f"pets.json was deleted compared to {base_ref}")
        else:
            try:
                cur_pets = json.loads(cur_pets_path.read_text(encoding="utf-8"))
                base_pet_ids = {p["id"] for p in base_pets if isinstance(p, dict) and p.get("id")}
                cur_pet_ids = {p["id"] for p in cur_pets if isinstance(p, dict) and p.get("id")}
                dropped_pets = sorted(base_pet_ids - cur_pet_ids)
                if dropped_pets:
                    errors.append(f"Pets dropped compared to {base_ref}: {', '.join(dropped_pets)}")
            except Exception as e:
                errors.append(f"Could not compare pets.json against {base_ref}: {e}")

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

        base_migs = bp.get("migrations") or []
        cur_migs = cp.get("migrations") or []
        if base_migs and len(cur_migs) < len(base_migs):
            errors.append(
                f"{pid}: migrations dropped from {len(base_migs)} to {len(cur_migs)} compared to {base_ref}"
            )

        base_confirmed = {r["id"] for r in bp.get("parents", []) if r.get("status") == "confirmed"}
        cur_parents = {r["id"] for r in cp.get("parents", [])}
        for par_id in sorted(base_confirmed - cur_parents):
            errors.append(f"{pid}: confirmed parent {par_id} was removed compared to {base_ref}")

    try:
        docs_prefix = rel("documents")
        base_docs = git_ls_tree(repo_root, base_ref, docs_prefix)
        repo_root_str = str(repo_root)
        for doc in sorted(base_docs):
            if not os.path.exists(os.path.join(repo_root_str, doc)):
                errors.append(f"Document deleted compared to {base_ref}: {doc}")
    except subprocess.CalledProcessError:
        pass


def main():
    parser = argparse.ArgumentParser(description="Validate family-tree data and prevent accidental overwrites.")
    parser.add_argument("--data", default=".", help="Directory containing people.json and sources.json")
    parser.add_argument("--base", help="Git ref to compare against (e.g. origin/main) for monotonic anti-overwrite checks")
    parser.add_argument(
        "--verify-html",
        action="store_true",
        help="Scan compiled explorer.html, index.html, api/_*.json, public/, and .ged exports for privacy leaks",
    )
    parser.add_argument("--html", help="Path to compiled explorer.html (default: <exports>/explorer.html)")
    parser.add_argument("--exports", help="Directory containing compiled HTML/API/GEDCOM exports (default: --data)")
    parser.add_argument("--gedcom", nargs="+", help="Explicit GEDCOM export file(s) to scan for privacy leaks")
    parser.add_argument("--public", help="Optional Vercel public/ directory to scan for leaked child assets")
    parser.add_argument(
        "--strict-geo",
        action="store_true",
        help="Treat unmapped or country-fallback birthplaces as fatal errors (also enabled automatically with --base)",
    )
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data).resolve()
    errors: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []
    people, sources = check_current_tree(
        data_dir, errors, warnings, infos, strict_geo=bool(args.strict_geo or args.base)
    )
    if args.base and people and sources:
        check_against_base(data_dir, args.base, people, sources, errors)

    html_summary = ""
    if args.verify_html:
        t_html = time.perf_counter()
        html_errors, checked_targets = verify_html_and_exports(
            data_dir,
            html_path=pathlib.Path(args.html) if args.html else None,
            exports_dir=pathlib.Path(args.exports) if args.exports else None,
            gedcom_paths=[pathlib.Path(g) for g in args.gedcom] if args.gedcom else None,
            public_dir=pathlib.Path(args.public) if args.public else None,
        )
        html_ms = (time.perf_counter() - t_html) * 1000
        errors.extend(html_errors)
        if not html_errors:
            html_summary = f"; HTML privacy gate passed ({len(checked_targets)} targets in {html_ms:.0f} ms)"

    if infos:
        print("INTEGRITY INFO:")
        for info in infos:
            print(f"  - {info}")

    if warnings:
        print("INTEGRITY WARNINGS:", file=sys.stderr)
        for w in warnings:
            print(f"  - {w}", file=sys.stderr)

    if errors:
        print("INTEGRITY CHECK FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)

    extra = f" (verified against {args.base})" if args.base else ""
    print(f"INTEGRITY CHECK PASSED: {len(people)} people, {len(sources)} sources{extra}{html_summary}")


if __name__ == "__main__":
    main()
