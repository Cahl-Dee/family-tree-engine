#!/usr/bin/env python3
"""Post-build HTML, API JSON, and GEDCOM privacy leak gate for family-tree-engine.

Scans compiled explorer.html, index.html, login.html, child_photos.txt,
api/_*.json, public/, and optional .ged exports against source people.json,
sources.json, site.json, and site_rules.json to guarantee zero privacy leaks.
"""
from __future__ import annotations

import html as _html
import json
import pathlib
import re
import sys
import unicodedata
from typing import Any

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from privacy_rules import (
    BARE_COUNTRIES_FOLD,
    CA_PROVS_FOLD,
    EMAIL_RE,
    MONTH_DAY_RE,
    MONTH_RE,
    NUMERIC_DOB_RE,
    PHONE_RE,
    UK_REGIONS_FOLD,
    US_ST_FOLD,
    ZIP_RE,
    build_city_leak_re,
    build_extra_region_states,
    check_living_pii_text,
    extract_year,
    find_living_name_mentions,
    fold,
    is_child_person,
    is_living_privacy,
    is_private_site_source,
    living_place,
    load_site_and_rules,
    validate_living_career_place,
)

EXACT_DOB_ES_RE = re.compile(
    r"\b\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)\s+de\s+\d{4}\b",
    re.I,
)

_MON_EN_3 = {
    "jan": "jan", "january": "jan",
    "feb": "feb", "february": "feb",
    "mar": "mar", "march": "mar",
    "apr": "apr", "april": "apr",
    "may": "may",
    "jun": "jun", "june": "jun",
    "jul": "jul", "july": "jul",
    "aug": "aug", "august": "aug",
    "sep": "sep", "sept": "sep", "september": "sep",
    "oct": "oct", "october": "oct",
    "nov": "nov", "november": "nov",
    "dec": "dec", "december": "dec",
}
_MON_NUM_BY_NAME: dict[str, int] = {
    "jan": 1, "january": 1, "ene": 1, "enero": 1,
    "feb": 2, "february": 2, "febrero": 2,
    "mar": 3, "march": 3, "marzo": 3,
    "apr": 4, "april": 4, "abr": 4, "abril": 4,
    "may": 5, "mayo": 5,
    "jun": 6, "june": 6, "junio": 6,
    "jul": 7, "july": 7, "julio": 7,
    "aug": 8, "august": 8, "ago": 8, "agosto": 8,
    "sep": 9, "sept": 9, "september": 9, "septiembre": 9,
    "oct": 10, "october": 10, "octubre": 10,
    "nov": 11, "november": 11, "noviembre": 11,
    "dec": 12, "december": 12, "dic": 12, "diciembre": 12,
}
_EN_MON_PATS = (
    "",
    r"jan(?:uary)?", r"feb(?:ruary)?", r"mar(?:ch)?", r"apr(?:il)?",
    r"may", r"jun(?:e)?", r"jul(?:y)?", r"aug(?:ust)?",
    r"sep(?:t(?:ember)?)?", r"oct(?:ober)?", r"nov(?:ember)?", r"dec(?:ember)?",
)
_ES_MON_PATS = (
    "",
    r"ene(?:ro)?", r"feb(?:rero)?", r"mar(?:zo)?", r"abr(?:il)?",
    r"mayo?", r"jun(?:io)?", r"jul(?:io)?", r"ago(?:sto)?",
    r"sep(?:t(?:iembre)?)?", r"oct(?:ubre)?", r"nov(?:iembre)?", r"dic(?:iembre)?",
)
ISO_DOB_RE = re.compile(r"\b(?:19|20)\d{2}[-/](?:0?[1-9]|1[0-2])[-/](?:0?[1-9]|[12]\d|3[01])\b")
_DMY_EXTRACT_RE = re.compile(r"\b0?(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s+(\d{4})\b", re.I)
_MDY_EXTRACT_RE = re.compile(r"\b([A-Za-z]+)\.?\s+0?(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I)
_ES_DMY_EXTRACT_RE = re.compile(r"\b0?(\d{1,2})\s+de\s+([A-Za-z]+)\s+de\s+(\d{4})\b", re.I)
_NUM_DMY_OR_MDY_RE = re.compile(r"\b0?(\d{1,2})[/-]0?(\d{1,2})[/-]((?:19|20)\d{2})\b")
_ISO_YMD_EXTRACT_RE = re.compile(r"\b((?:19|20)\d{2})[-/]0?(\d{1,2})[-/]0?(\d{1,2})\b")
_BIRTH_CTX_RE = re.compile(r"\b(?:born|birth|b\.|bapti[sz]|naci[oó]|nacimiento|bautizad[oa])\b", re.I)
_HIST_YEAR_DATE_RE = re.compile(
    r"\b(?:\d{1,2}\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)|"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?)"
    r"(?:,?\s+(\d{4}))?\b",
    re.I,
)
_ES_YEAR_DATE_RE = re.compile(
    r"\b\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)\s+de\s+(\d{4})\b",
    re.I,
)
_DETAILS_RE = re.compile(r"<details>\s*<summary>(.*?)</summary>(.*?)</details>", re.I | re.DOTALL)
_TAG_STRIP_RE = re.compile(r"<[^>]+>")
_WIKILINK_RE = re.compile(r"\[\[([^|\]]+)\|([^\]]*)\]\]")
_PAREN_STRIP_RE = re.compile(r"\s*\([^)]*\)")
_GED_LINE_RE = re.compile(r"^\s*(\d+)\s+(?:(@[^@\s]+@)\s+)?([A-Za-z0-9_]+)(?:\s(.*))?$")
_GED_XREF_RE = re.compile(r"@[A-Za-z0-9_.:-]+@")
_EXT_SUB_RE = re.compile(r"\.[^.]+$")


def _has_exact_dob(text: str) -> bool:
    if not text:
        return False
    return bool(
        MONTH_DAY_RE.search(text)
        or NUMERIC_DOB_RE.search(text)
        or EXACT_DOB_ES_RE.search(text)
        or ISO_DOB_RE.search(text)
    )


def _iter_strings(obj: Any, path: str = ""):
    if isinstance(obj, str):
        if obj:
            yield path, obj
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            yield from _iter_strings(item, f"{path}[{idx}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            sub = f"{path}.{k}" if path else str(k)
            yield from _iter_strings(v, sub)


def _compile_word_alt_re(terms: set[str] | list[str]) -> re.Pattern[str] | None:
    cleaned = sorted({t for t in terms if t}, key=len, reverse=True)
    if not cleaned:
        return None
    return re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(t) for t in cleaned) + r")(?![A-Za-z0-9_])", re.I)


def _build_exact_dob_patterns(born: str) -> list[str]:
    raw = re.sub(r"\s+", " ", (born or "").strip())
    if not raw or not _has_exact_dob(raw):
        return []
    pats: list[str] = [r"(?<!\w)" + re.sub(r"\\\s+", r"\\s+", re.escape(raw)) + r"(?!\w)"]
    ymd_cands: list[tuple[int, int, int]] = []

    m_es = _ES_DMY_EXTRACT_RE.search(raw)
    if m_es and m_es.group(2).lower() in _MON_NUM_BY_NAME:
        ymd_cands.append((int(m_es.group(3)), _MON_NUM_BY_NAME[m_es.group(2).lower()], int(m_es.group(1))))

    m_dmy = _DMY_EXTRACT_RE.search(raw)
    if m_dmy and m_dmy.group(2).lower() in _MON_NUM_BY_NAME:
        ymd_cands.append((int(m_dmy.group(3)), _MON_NUM_BY_NAME[m_dmy.group(2).lower()], int(m_dmy.group(1))))

    m_mdy = _MDY_EXTRACT_RE.search(raw)
    if m_mdy and m_mdy.group(1).lower() in _MON_NUM_BY_NAME:
        ymd_cands.append((int(m_mdy.group(3)), _MON_NUM_BY_NAME[m_mdy.group(1).lower()], int(m_mdy.group(2))))

    m_iso = _ISO_YMD_EXTRACT_RE.search(raw)
    if m_iso:
        ymd_cands.append((int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))))

    m_num = _NUM_DMY_OR_MDY_RE.search(raw)
    if m_num:
        a, b, y = int(m_num.group(1)), int(m_num.group(2)), int(m_num.group(3))
        if a <= 12 and b <= 31:
            ymd_cands.append((y, a, b))
        if b <= 12 and a <= 31 and a != b:
            ymd_cands.append((y, b, a))

    seen_ymd: set[tuple[int, int, int]] = set()
    for y, mo, d in ymd_cands:
        if not (1 <= mo <= 12 and 1 <= d <= 31):
            continue
        if (y, mo, d) in seen_ymd:
            continue
        seen_ymd.add((y, mo, d))
        en_pat = _EN_MON_PATS[mo]
        es_pat = _ES_MON_PATS[mo]
        d_pat = f"0?{d}"
        m_pat = f"0?{mo}"
        pats.extend([
            rf"\b{d_pat}(?:st|nd|rd|th)?\s+{en_pat}\.?,?\s+{y}\b",
            rf"\b{en_pat}\.?\s+{d_pat}(?:st|nd|rd|th)?,?\s+{y}\b",
            rf"\b{d_pat}\s+de\s+{es_pat}\s+de\s+{y}\b",
            rf"\b{y}[-/]{m_pat}[-/]{d_pat}\b",
            rf"\b{m_pat}[/-]{d_pat}[/-]{y}\b",
        ])
        if mo != d:
            pats.append(rf"\b{d_pat}[/-]{m_pat}[/-]{y}\b")
    return list(dict.fromkeys(pats))


def _extract_stripped_towns(place_str: str | None, rules: dict) -> list[str]:
    if not place_str or "," not in place_str:
        return []
    parts = [x.strip() for x in place_str.split(",") if x.strip()]
    if len(parts) < 2:
        return []
    raw_town = parts[0]
    if len(raw_town) < 3:
        return []
    stripped = living_place(place_str, rules)
    stripped_segs = {fold(seg.strip()) for seg in stripped.split(",") if seg.strip()}
    ft = fold(raw_town)
    if ft in stripped_segs or ft in BARE_COUNTRIES_FOLD:
        return []
    return [raw_town]


def _collect_privacy_context(people: list[dict], sources: dict[str, dict], rules: dict) -> dict[str, Any]:
    by_id: dict[str, dict] = {p["id"]: p for p in people if isinstance(p, dict) and p.get("id")}
    living_ids: set[str] = set()
    child_ids: set[str] = set()
    living_non_child_ids: set[str] = set()
    for pid, p in by_id.items():
        if is_child_person(p):
            child_ids.add(pid)
        if is_living_privacy(p, rules):
            living_ids.add(pid)
            if pid not in child_ids:
                living_non_child_ids.add(pid)

    dead_used_sids: set[str] = set()
    deceased_place_segs: set[str] = set()
    for pid, p in by_id.items():
        if pid in living_ids or pid in child_ids:
            continue
        for sid in p.get("sources") or ():
            dead_used_sids.add(sid)
        for field in ("careers", "education", "news"):
            for item in p.get(field) or ():
                if isinstance(item, dict) and item.get("source"):
                    dead_used_sids.add(item["source"])
        for pf in (p.get("birthplace"), p.get("deathplace"), p.get("buried")):
            if isinstance(pf, str) and pf.strip():
                for seg in pf.split(","):
                    fs = fold(seg.strip())
                    if fs:
                        deceased_place_segs.add(fs)
        for field in ("careers", "education"):
            for item in p.get(field) or ():
                if isinstance(item, dict) and isinstance(item.get("place"), str):
                    for seg in item["place"].split(","):
                        fs = fold(seg.strip())
                        if fs:
                            deceased_place_segs.add(fs)
        for mig in p.get("migrations") or ():
            if isinstance(mig, dict):
                for mk in ("from", "to"):
                    val = mig.get(mk)
                    if isinstance(val, str):
                        for seg in val.split(","):
                            fs = fold(seg.strip())
                            if fs:
                                deceased_place_segs.add(fs)
        for ev in p.get("ev") or ():
            if isinstance(ev, dict):
                for ek in ("place", "from"):
                    val = ev.get(ek)
                    if isinstance(val, str):
                        for seg in val.split(","):
                            fs = fold(seg.strip())
                            if fs:
                                deceased_place_segs.add(fs)

    for town, cfg in (rules.get("place_context") or {}).items():
        ft = fold(town.strip())
        if ft:
            deceased_place_segs.add(ft)
        if isinstance(cfg, dict):
            ph = cfg.get("photo")
            if isinstance(ph, dict) and isinstance(ph.get("place"), str):
                for seg in ph["place"].split(","):
                    fs = fold(seg.strip())
                    if fs:
                        deceased_place_segs.add(fs)

    private_sids: set[str] = set()
    shows_child_assets: set[str] = set()
    for sid, s in sources.items():
        if not isinstance(s, dict):
            continue
        url = str(s.get("url") or "").strip()
        lf = str(s.get("local_file") or "").strip()
        if is_private_site_source(sid, s.get("title", ""), rules) or "private_archive" in (url + " " + lf).lower():
            private_sids.add(sid)
        if s.get("shows_child"):
            if url:
                shows_child_assets.add(url)
            if lf:
                shows_child_assets.add(lf)

    adult_photos = {
        p["photo"].strip()
        for pid, p in by_id.items()
        if pid not in child_ids and isinstance(p.get("photo"), str) and p["photo"].strip()
    }
    child_photos = {
        by_id[pid]["photo"].strip()
        for pid in child_ids
        if isinstance(by_id[pid].get("photo"), str) and by_id[pid]["photo"].strip()
    } | shows_child_assets
    child_photos -= adult_photos
    local_child_photos = {u for u in child_photos if u.startswith(("documents/", "ancestry/media/"))}
    child_thumb_photos = {"thumbs/" + _EXT_SUB_RE.sub(".jpg", u) for u in local_child_photos}
    forbidden_child_assets = child_photos | child_thumb_photos

    living_dob_pats: list[str] = []
    living_dob_by_pid: dict[str, re.Pattern[str]] = {}
    living_towns_by_pid: dict[str, list[str]] = {}
    living_only_stripped_towns: set[str] = set()
    living_folded_names: set[str] = set()
    under13_folded_names: set[str] = set()
    living_or_child_summary_names: set[str] = set()
    deceased_summary_names: set[str] = set()

    for pid, p in by_id.items():
        name_clean = _PAREN_STRIP_RE.sub("", str(p.get("name") or "")).strip()
        fn = fold(name_clean)
        if pid in living_ids or pid in child_ids:
            if p.get("name"):
                living_or_child_summary_names.add(str(p["name"]))
            if len(fn) >= 5 and " " in fn:
                living_folded_names.add(fn)
            if pid in child_ids and len(fn) >= 5 and " " in fn:
                under13_folded_names.add(fn)
        else:
            if p.get("name"):
                deceased_summary_names.add(str(p["name"]))

        if pid in living_ids:
            born = str(p.get("born") or "")
            pats = _build_exact_dob_patterns(born)
            if pats:
                living_dob_pats.extend(pats)
                living_dob_by_pid[pid] = re.compile("(?:" + "|".join(pats) + ")", re.I)

        if pid in living_non_child_ids:
            towns: list[str] = []
            for pl_cand in [p.get("birthplace"), p.get("deathplace"), p.get("buried")]:
                towns.extend(_extract_stripped_towns(pl_cand, rules))
            for mig in p.get("migrations") or ():
                if isinstance(mig, dict):
                    towns.extend(_extract_stripped_towns(mig.get("from"), rules))
                    towns.extend(_extract_stripped_towns(mig.get("to"), rules))
            for fld in ("careers", "education"):
                for item in p.get(fld) or ():
                    if isinstance(item, dict):
                        towns.extend(_extract_stripped_towns(item.get("place"), rules))
            for ev in p.get("ev") or ():
                if isinstance(ev, dict):
                    towns.extend(_extract_stripped_towns(ev.get("place"), rules))
                    towns.extend(_extract_stripped_towns(ev.get("from"), rules))
                elif isinstance(ev, (list, tuple)):
                    for pos in (3, 4):
                        if len(ev) > pos and isinstance(ev[pos], str):
                            towns.extend(_extract_stripped_towns(ev[pos], rules))
            dedup_towns = list(dict.fromkeys(towns))
            if dedup_towns:
                living_towns_by_pid[pid] = dedup_towns
                for tw in dedup_towns:
                    if fold(tw) not in deceased_place_segs:
                        living_only_stripped_towns.add(fold(tw))

    living_dob_re = re.compile("(?:" + "|".join(dict.fromkeys(living_dob_pats)) + ")", re.I) if living_dob_pats else None
    living_name_re = _compile_word_alt_re(living_folded_names)
    under13_name_re = _compile_word_alt_re(under13_folded_names)
    child_id_re = _compile_word_alt_re(child_ids)
    city_leak_re = build_city_leak_re(rules)
    living_cutoff_year = int((rules or {}).get("living_cutoff_year", 1917))

    living_only_sids: set[str] = set()
    living_record_literal = rules.get("living_record_literal_replacements") or {}
    for sid in sources:
        if sid not in dead_used_sids and sid not in living_record_literal:
            living_only_sids.add(sid)
    for sid in rules.get("living_records") or ():
        if sid not in living_record_literal:
            living_only_sids.add(sid)

    return {
        "by_id": by_id,
        "living_ids": living_ids,
        "child_ids": child_ids,
        "living_non_child_ids": living_non_child_ids,
        "dead_used_sids": dead_used_sids,
        "living_only_sids": living_only_sids,
        "private_sids": private_sids,
        "child_photos": child_photos,
        "local_child_photos": local_child_photos,
        "child_thumb_photos": child_thumb_photos,
        "forbidden_child_assets": forbidden_child_assets,
        "living_dob_re": living_dob_re,
        "living_dob_by_pid": living_dob_by_pid,
        "living_towns_by_pid": living_towns_by_pid,
        "living_only_stripped_towns": living_only_stripped_towns,
        "living_name_re": living_name_re,
        "under13_name_re": under13_name_re,
        "child_id_re": child_id_re,
        "city_leak_re": city_leak_re,
        "living_cutoff_year": living_cutoff_year,
        "living_or_child_summary_names": living_or_child_summary_names,
        "deceased_summary_names": deceased_summary_names,
    }


def _is_valid_living_region_label(val: str, rules: dict) -> bool:
    """Allow State/Region, Country, bare Country, or bare Admin-1 region label produced by geocoder.geo(bp)."""
    if validate_living_career_place(val, rules):
        return True
    if not val or "," in val:
        return False
    fv = fold(val)
    if fv in US_ST_FOLD or fv in CA_PROVS_FOLD or fv in UK_REGIONS_FOLD:
        return True
    return any(fv in st_set for st_set in build_extra_region_states(rules).values())


def _check_living_person_node(
    pid: str,
    node: dict,
    p_src: dict,
    ctx: dict[str, Any],
    rules: dict,
    label_prefix: str,
    errors: list[str],
) -> None:
    if node.get("bd"):
        errors.append(f"[{label_prefix}] Living person {pid} has non-empty exact birth date field 'bd' ({node['bd']!r})")
    bt = str(node.get("bt") or "")
    if bt and (MONTH_RE.search(bt) or _has_exact_dob(bt)):
        errors.append(f"[{label_prefix}] Living person {pid} has month/day birth text 'bt' ({bt!r})")

    for forb in ("dp", "bur", "dll", "dpl", "bll", "bpl"):
        if node.get(forb):
            errors.append(f"[{label_prefix}] Living person {pid} has forbidden death/burial field {forb!r}")

    bp_val = str(node.get("bp") or "").strip()
    if bp_val and not validate_living_career_place(bp_val, rules):
        errors.append(f"[{label_prefix}] Living person {pid}.bp={bp_val!r} is not redacted to State/Region, Country")
    pl_val = str(node.get("pl") or "").strip()
    if pl_val and not _is_valid_living_region_label(pl_val, rules):
        errors.append(f"[{label_prefix}] Living person {pid}.pl={pl_val!r} leaks town/precision")

    for idx, c in enumerate(node.get("cr") or ()):
        if isinstance(c, dict):
            cpl = str(c.get("place") or "").strip()
            if cpl and not validate_living_career_place(cpl, rules):
                errors.append(f"[{label_prefix}] Living person {pid}.cr[{idx}].place={cpl!r} leaks precision")

    for idx, ed in enumerate(node.get("ed") or ()):
        if isinstance(ed, dict):
            epl = str(ed.get("place") or "").strip()
            if epl and not validate_living_career_place(epl, rules):
                errors.append(f"[{label_prefix}] Living person {pid}.ed[{idx}].place={epl!r} leaks precision")

    for idx, ev in enumerate(node.get("ev") or ()):
        if isinstance(ev, (list, tuple)):
            dt_val = str(ev[2]) if len(ev) > 2 and ev[2] else ""
            if dt_val and _has_exact_dob(dt_val):
                errors.append(f"[{label_prefix}] Living person {pid}.ev[{idx}] has exact month/day date ({dt_val!r})")
            for pos in (3, 4):
                if len(ev) > pos and isinstance(ev[pos], str) and ev[pos].strip():
                    if not validate_living_career_place(ev[pos].strip(), rules):
                        errors.append(f"[{label_prefix}] Living person {pid}.ev[{idx}][{pos}]={ev[pos]!r} leaks precision")
            for pos in (6, 8):
                if len(ev) > pos and isinstance(ev[pos], str) and ev[pos].strip():
                    if not _is_valid_living_region_label(ev[pos].strip(), rules):
                        errors.append(f"[{label_prefix}] Living person {pid}.ev[{idx}][{pos}]={ev[pos]!r} leaks precision")
        elif isinstance(ev, dict):
            epl = str(ev.get("place") or "").strip()
            if epl and not validate_living_career_place(epl, rules):
                errors.append(f"[{label_prefix}] Living person {pid}.ev[{idx}].place={epl!r} leaks precision")

    dob_re = ctx["living_dob_by_pid"].get(pid) or ctx["living_dob_re"]
    raw_towns = ctx["living_towns_by_pid"].get(pid, [])
    town_re = _compile_word_alt_re(set(raw_towns)) if raw_towns else None

    scan_fields = ("bt", "bp", "pl", "no", "no_es", "on", "cr", "ed", "nw", "ev", "med")
    skip_subkeys = {"source", "confidence", "category", "k"}
    for fld in scan_fields:
        val = node.get(fld)
        if not val:
            continue
        for sub_path, s_val in _iter_strings(val, f"{pid}.{fld}"):
            leaf_key = sub_path.rsplit(".", 1)[-1]
            if "private_archive" in s_val.lower():
                errors.append(f"[{label_prefix}] {sub_path} references private_archive")
            if leaf_key in skip_subkeys:
                continue
            if _has_exact_dob(s_val):
                errors.append(f"[{label_prefix}] Living person {sub_path} contains exact month/day date ({s_val!r})")
            elif dob_re and dob_re.search(s_val):
                errors.append(f"[{label_prefix}] Living person {sub_path} leaks source DOB ({s_val!r})")
            if fld not in ("med",) or leaf_key not in ("u", "eu"):
                for pii_msg in check_living_pii_text(s_val, f"{label_prefix}:{sub_path}", rules):
                    errors.append(f"[{label_prefix}] Living PII leak in {pii_msg}")
            if town_re and town_re.search(s_val):
                errors.append(f"[{label_prefix}] Living person {sub_path} leaks stripped town ({s_val!r})")


def _check_child_person_node(
    pid: str,
    node: dict,
    label_prefix: str,
    errors: list[str],
) -> None:
    if not node.get("u13"):
        errors.append(f"[{label_prefix}] Under-13 person {pid} is missing truthy u13 flag")
    forbidden = (
        "img", "med", "b", "bt", "bd", "d", "dt", "dd", "bp", "dp", "pl",
        "ll", "dll", "dpl", "bll", "bpl", "bur", "cr", "ed", "nw",
        "no", "no_es", "on", "ev", "s", "x", "hasImg", "medCnt",
    )
    for k in forbidden:
        if node.get(k):
            errors.append(f"[{label_prefix}] Under-13 person {pid} has forbidden non-empty field {k!r}")


def _check_deceased_corpus_text(
    text: str,
    loc: str,
    ctx: dict[str, Any],
    errors: list[str],
    *,
    allow_living_names: bool = False,
) -> None:
    """Check deceased-only annotations or story text without US_TOWN/STREET/HEALTH historical false positives."""
    if not text:
        return
    low = text.lower()
    if "private_archive" in low:
        errors.append(f"Privacy violation in {loc}: references private_archive")
    if "@" in text and EMAIL_RE.search(text):
        errors.append(f"Privacy violation in {loc}: contains email address")
    if PHONE_RE.search(text):
        errors.append(f"Privacy violation in {loc}: contains phone number")
    if ZIP_RE.search(text):
        errors.append(f"Privacy violation in {loc}: contains ZIP code")
    if ctx["city_leak_re"] and ctx["city_leak_re"].search(text):
        errors.append(f"Privacy violation in {loc}: matches city_leak_re")
    if ctx["living_dob_re"] and ctx["living_dob_re"].search(text):
        errors.append(f"Privacy violation in {loc}: contains living person's exact DOB")

    ft = fold(text)
    has_living_name = bool(ctx["living_name_re"] and ctx["living_name_re"].search(ft))
    if not allow_living_names and has_living_name:
        errors.append(f"Privacy violation in {loc}: references living person full name")
    elif ctx["under13_name_re"] and ctx["under13_name_re"].search(ft):
        errors.append(f"Privacy violation in {loc}: references under-13 person full name")

    # Flag post-cutoff exact month/day dates when paired with a living name or birth-event context
    if has_living_name or _BIRTH_CTX_RE.search(text):
        cutoff = ctx["living_cutoff_year"]
        for rx in (_HIST_YEAR_DATE_RE, _ES_YEAR_DATE_RE):
            for m in rx.finditer(text):
                y_str = m.group(1)
                if y_str and int(y_str) >= cutoff:
                    errors.append(f"Privacy violation in {loc}: post-cutoff exact date {m.group(0)!r} in living/birth context")
                    break

    if has_living_name and ctx["living_only_stripped_towns"]:
        town_re = _compile_word_alt_re(ctx["living_only_stripped_towns"])
        if town_re and town_re.search(ft):
            errors.append(f"Privacy violation in {loc}: living name paired with stripped living town")


def _check_annotations_payload(
    ann_obj: Any,
    dn: dict[str, dict],
    ctx: dict[str, Any],
    label: str,
    errors: list[str],
) -> None:
    if not isinstance(ann_obj, dict):
        return
    by_id = ctx["by_id"]
    living_ids = ctx["living_ids"]
    child_ids = ctx["child_ids"]
    child_photos = ctx["forbidden_child_assets"]

    for doc_key, ann in ann_obj.items():
        if "private_archive" in str(doc_key).lower():
            errors.append(f"[{label}] Annotation key {doc_key!r} references private_archive")
        if str(doc_key) in child_photos:
            errors.append(f"[{label}] Annotation key {doc_key!r} references child/shows_child asset")
        if not isinstance(ann, dict):
            continue

        ref_pids: list[str] = []
        if isinstance(ann.get("people"), list):
            ref_pids.extend(str(x) for x in ann["people"] if x is not None)
        for cidx, co in enumerate(ann.get("callouts") or ()):
            if not isinstance(co, dict):
                continue
            if co.get("person"):
                ref_pids.append(str(co["person"]))
            if isinstance(co.get("people"), list):
                ref_pids.extend(str(x) for x in co["people"] if x is not None)

        for pid in ref_pids:
            if pid not in by_id:
                errors.append(f"[{label}] Annotation {doc_key!r} references unknown person id {pid!r}")
                continue
            if pid in child_ids or dn.get(pid, {}).get("u13"):
                errors.append(f"[{label}] Annotation {doc_key!r} leaks under-13 person id {pid!r}")
            elif pid in living_ids or dn.get(pid, {}).get("lv"):
                errors.append(f"[{label}] Annotation {doc_key!r} leaks living person id {pid!r}")

        for sub_path, s_val in _iter_strings(ann, f"{label}:{doc_key}"):
            for cp in child_photos:
                if cp in s_val:
                    errors.append(f"[{label}] Annotation {sub_path} references child/shows_child asset {cp!r}")
            if ctx["child_id_re"] and ctx["child_id_re"].search(s_val):
                errors.append(f"[{label}] Annotation {sub_path} leaks under-13 person id")
            _check_deceased_corpus_text(s_val, sub_path, ctx, errors, allow_living_names=False)


def _check_stories_payload(
    stories_obj: Any,
    ctx: dict[str, Any],
    label: str,
    errors: list[str],
) -> None:
    if not isinstance(stories_obj, dict):
        return
    child_ids = ctx["child_ids"]
    child_photos = ctx["forbidden_child_assets"]
    child_id_re = ctx["child_id_re"]

    for ch in stories_obj.get("chapters") or ():
        if not isinstance(ch, dict):
            continue
        cid = ch.get("id", "?")
        bp = ch.get("branch_person")
        if bp and bp in child_ids:
            errors.append(f"[{label}] Story chapter {cid!r} has under-13 branch_person {bp!r}")
        for pid in ch.get("tree_roles") or ():
            if pid in child_ids:
                errors.append(f"[{label}] Story chapter {cid!r} tree_roles leaks under-13 id {pid!r}")
        for sid in ch.get("sources") or ():
            if sid in ctx["private_sids"]:
                errors.append(f"[{label}] Story chapter {cid!r} cites private source {sid!r}")

    for tl_idx, item in enumerate(stories_obj.get("timeline") or ()):
        if not isinstance(item, dict):
            continue
        for pid in item.get("people") or ():
            if pid in child_ids:
                errors.append(f"[{label}] Story timeline[{tl_idx}].people leaks under-13 id {pid!r}")
        img = item.get("image")
        if img and img in child_photos:
            errors.append(f"[{label}] Story timeline[{tl_idx}].image leaks child photo {img!r}")

    for sub_path, s_val in _iter_strings(stories_obj, label):
        for cp in child_photos:
            if cp in s_val:
                errors.append(f"[{label}] {sub_path} leaks child photo {cp!r}")
        if child_id_re and child_id_re.search(s_val):
            errors.append(f"[{label}] {sub_path} leaks under-13 person id")
        for m in _WIKILINK_RE.finditer(s_val):
            if m.group(1) in child_ids:
                errors.append(f"[{label}] {sub_path} wikilink leaks under-13 id {m.group(1)!r}")
        _check_deceased_corpus_text(s_val, sub_path, ctx, errors, allow_living_names=False)


def _check_research_payload(
    rq_obj: Any,
    ctx: dict[str, Any],
    rules: dict,
    label: str,
    errors: list[str],
) -> None:
    if not isinstance(rq_obj, dict):
        return
    child_ids = ctx["child_ids"]
    living_ids = ctx["living_ids"]
    child_id_re = ctx["child_id_re"]
    town_re = _compile_word_alt_re(ctx["living_only_stripped_towns"]) if ctx["living_only_stripped_towns"] else None

    for k in rq_obj:
        if k in child_ids:
            errors.append(f"[{label}] Research payload key leaks under-13 id {k!r}")
        elif k in living_ids:
            errors.append(f"[{label}] Research payload key leaks living id {k!r}")

    for sub_path, s_val in _iter_strings(rq_obj, label):
        if "private_archive" in s_val.lower():
            errors.append(f"[{label}] {sub_path} references private_archive")
        if child_id_re and child_id_re.search(s_val):
            errors.append(f"[{label}] {sub_path} leaks under-13 person id")
        if _has_exact_dob(s_val):
            # Research summaries may mention historical dates, so check living DOBs + living PII explicitly
            if ctx["living_dob_re"] and ctx["living_dob_re"].search(s_val):
                errors.append(f"[{label}] {sub_path} leaks living exact DOB")
        for pii_msg in check_living_pii_text(s_val, f"{label}:{sub_path}", rules):
            errors.append(f"[{label}] PII leak in {pii_msg}")
        if ctx["living_name_re"] and ctx["living_name_re"].search(fold(s_val)):
            errors.append(f"[{label}] {sub_path} leaks living person full name")
        if town_re and town_re.search(fold(s_val)):
            errors.append(f"[{label}] {sub_path} leaks living-only stripped town")


def _check_sources_map(
    s_map: Any,
    ctx: dict[str, Any],
    rules: dict,
    label: str,
    errors: list[str],
) -> None:
    if not isinstance(s_map, dict):
        return
    private_sids = ctx["private_sids"]
    living_only_sids = ctx["living_only_sids"]
    child_photos = ctx["forbidden_child_assets"]
    living_dob_re = ctx["living_dob_re"]
    town_re = _compile_word_alt_re(ctx["living_only_stripped_towns"]) if ctx["living_only_stripped_towns"] else None

    for sid, sv in s_map.items():
        if sid in private_sids:
            errors.append(f"[{label}] Private source {sid!r} leaked into compiled sources")
        if not isinstance(sv, dict):
            continue
        title = str(sv.get("t") or "")
        if "private_archive" in title.lower():
            errors.append(f"[{label}] Source {sid!r} title references private_archive")
        u = str(sv.get("u") or "")
        if "private_archive" in u.lower() or u in child_photos:
            errors.append(f"[{label}] Source {sid!r} url leaks private/child asset {u!r}")
        for lf in sv.get("l") or ():
            if "private_archive" in str(lf).lower() or lf in child_photos:
                errors.append(f"[{label}] Source {sid!r} local_file leaks private/child asset {lf!r}")
        if sid in living_only_sids:
            if _has_exact_dob(title) or (living_dob_re and living_dob_re.search(title)):
                errors.append(f"[{label}] Living-only source {sid!r} title leaks exact DOB ({title!r})")
            for pii_msg in check_living_pii_text(title, f"{label}.S[{sid}].t", rules):
                errors.append(f"[{label}] Living-only source {pii_msg}")
            if town_re and town_re.search(fold(title)):
                errors.append(f"[{label}] Living-only source {sid!r} title leaks stripped living town ({title!r})")


def _check_place_ll_map(
    place_ll: Any,
    ctx: dict[str, Any],
    label: str,
    errors: list[str],
) -> None:
    if not isinstance(place_ll, dict):
        return
    living_only_towns = ctx["living_only_stripped_towns"]
    if not living_only_towns:
        return
    for key in place_ll:
        first_seg = fold(str(key).split(",")[0].strip())
        if first_seg and first_seg in living_only_towns:
            errors.append(f"[{label}] place_ll key {key!r} leaks living-only stripped town")


def _check_index_html(
    index_path: pathlib.Path,
    ctx: dict[str, Any],
    errors: list[str],
) -> None:
    text = index_path.read_text(encoding="utf-8")
    if "private_archive" in text.lower():
        errors.append(f"[{index_path.name}] References private_archive")
    for cp in ctx["forbidden_child_assets"]:
        if cp in text:
            errors.append(f"[{index_path.name}] Leaks child photo path {cp!r}")

    living_names = ctx["living_or_child_summary_names"]
    deceased_names = ctx["deceased_summary_names"]
    dob_re = ctx["living_dob_re"]

    for m in _DETAILS_RE.finditer(text):
        summary = _html.unescape(_TAG_STRIP_RE.sub("", m.group(1))).strip()
        body = m.group(2)
        if summary not in living_names:
            continue
        # If both a living and deceased person share the exact same name, deceased cards always have "(...-...)".
        if summary in deceased_names and summary not in living_names:
            continue
        body_plain = _html.unescape(body)
        for forb_lbl in ("born:", "birthplace:", "died:", "buried:", "Career:", "Education:", "News:", "Migrations:", "Also recorded as:"):
            if forb_lbl in body_plain:
                errors.append(f"[{index_path.name}] Living/under-13 card {summary!r} leaks {forb_lbl}")
        if re.search(r"<div\s+class=['\"]?s['\"]?>", body, re.I):
            errors.append(f"[{index_path.name}] Living/under-13 card {summary!r} leaks note/source <div class=s>")
        # Every <div> inside a living/under-13 card may only be parent: or spouse:
        for div_m in re.finditer(r"<div\b[^>]*>(.*?)</div>", body, re.I | re.DOTALL):
            inner = _html.unescape(_TAG_STRIP_RE.sub("", div_m.group(1))).strip()
            if inner and not inner.startswith(("parent:", "spouse:")):
                errors.append(f"[{index_path.name}] Living/under-13 card {summary!r} has unexpected line {inner!r}")
        if _has_exact_dob(body_plain) or (dob_re and dob_re.search(body_plain)):
            errors.append(f"[{index_path.name}] Living/under-13 card {summary!r} leaks exact DOB")

    if dob_re:
        # Also verify no living person's exact DOB appears outside deceased cards
        stripped_text = _DETAILS_RE.sub(
            lambda dm: "" if _html.unescape(_TAG_STRIP_RE.sub("", dm.group(1))).strip() not in living_names else dm.group(0),
            text,
        )
        if dob_re.search(stripped_text):
            errors.append(f"[{index_path.name}] Leaks living person's exact DOB")


def _extract_explorer_payload(html_path: pathlib.Path, errors: list[str]) -> tuple[str, dict | None]:
    html_text = html_path.read_text(encoding="utf-8")
    if "private_archive" in html_text.lower():
        errors.append(f"[{html_path.name}] Contains 'private_archive'")
    idx = html_text.find("const D=")
    if idx == -1:
        errors.append(f"[{html_path.name}] Missing 'const D=' compiled data payload")
        return html_text, None
    brace_idx = html_text.find("{", idx)
    if brace_idx == -1:
        errors.append(f"[{html_path.name}] Malformed 'const D=' payload (missing opening '{{')")
        return html_text, None
    try:
        payload, _ = json.JSONDecoder().raw_decode(html_text, brace_idx)
    except json.JSONDecodeError as exc:
        errors.append(f"[{html_path.name}] Failed to decode 'const D=' JSON payload: {exc}")
        return html_text, None
    if not isinstance(payload, dict) or not isinstance(payload.get("N"), dict):
        errors.append(f"[{html_path.name}] Decoded 'const D=' payload missing dict 'N'")
        return html_text, None
    return html_text, payload


_ANSEL_SPACING: dict[int, str] = {
    0xA1: "\u0141", 0xA2: "\u00D8", 0xA3: "\u0110", 0xA4: "\u00DE", 0xA5: "\u00C6", 0xA6: "\u0152",
    0xA7: "\u02B9", 0xA8: "\u00B7", 0xA9: "\u266D", 0xAA: "\u00AE", 0xAB: "\u00B1", 0xAC: "\u01A0",
    0xAD: "\u01AF", 0xAE: "\u02BC", 0xB0: "\u02BB", 0xB1: "\u0142", 0xB2: "\u00F8", 0xB3: "\u0111",
    0xB4: "\u00FE", 0xB5: "\u00E6", 0xB6: "\u0153", 0xB7: "\u02BA", 0xB8: "\u0131", 0xB9: "\u00A3",
    0xBA: "\u00F0", 0xBC: "\u01A1", 0xBD: "\u01B0", 0xC0: "\u00B0", 0xC1: "\u2113", 0xC3: "\u00A9",
    0xC4: "\u266F", 0xC5: "\u00BF", 0xC6: "\u00A1", 0xCF: "\u00DF",
}
_ANSEL_COMBINING: dict[int, str] = {
    0xE0: "\u0309", 0xE1: "\u0300", 0xE2: "\u0301", 0xE3: "\u0302", 0xE4: "\u0303", 0xE5: "\u0304",
    0xE6: "\u0306", 0xE7: "\u0307", 0xE8: "\u0308", 0xE9: "\u030C", 0xEA: "\u030A", 0xEB: "\u0361",
    0xEC: "\u0360", 0xED: "\u0315", 0xEE: "\u030B", 0xEF: "\u0310", 0xF0: "\u0327", 0xF1: "\u0328",
    0xF2: "\u0323", 0xF3: "\u0324", 0xF4: "\u0325", 0xF5: "\u0333", 0xF6: "\u0332", 0xF7: "\u0326",
    0xF8: "\u031C", 0xF9: "\u032E", 0xFA: "\uFE20", 0xFB: "\uFE21", 0xFE: "\u0313",
}


def _decode_ansel(raw: bytes) -> str:
    out: list[str] = []
    pending: list[str] = []
    for b in raw:
        if b in _ANSEL_COMBINING:
            pending.append(_ANSEL_COMBINING[b])
            continue
        if b < 0x80:
            ch = chr(b)
        elif b in _ANSEL_SPACING:
            ch = _ANSEL_SPACING[b]
        else:
            ch = chr(b)
        out.append(ch)
        if pending:
            out.extend(pending)
            pending.clear()
    if pending:
        out.extend(pending)
    return unicodedata.normalize("NFC", "".join(out))


def _decode_gedcom_bytes(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    sample = raw[:200]
    if b"\x00" in sample:
        try:
            return raw.decode("utf-16-le" if sample.find(b"\x00") % 2 == 1 else "utf-16-be")
        except UnicodeDecodeError:
            pass
    head_peek = raw[:4096].decode("ascii", errors="ignore")
    m_char = re.search(r"^\s*1\s+CHAR\s+([^\r\n]+)", head_peek, re.M | re.I)
    declared = m_char.group(1).strip().upper() if m_char else ""
    if declared == "ANSEL":
        return _decode_ansel(raw)
    if declared in ("ANSI", "WINDOWS-1252", "CP1252"):
        return raw.decode("cp1252", errors="replace")
    if declared in ("LATIN1", "ISO-8859-1", "ISO8859-1"):
        return raw.decode("latin-1", errors="replace")
    if declared == "ASCII":
        try:
            return raw.decode("ascii")
        except UnicodeDecodeError:
            return raw.decode("latin-1", errors="replace")
    if declared in ("UNICODE", "UTF-16", "UTF16"):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _detect_ged_v7(lines: list[str]) -> bool:
    in_head = False
    in_gedc = False
    for raw_line in lines:
        line = raw_line.lstrip("\ufeff")
        if not line.strip():
            continue
        m = _GED_LINE_RE.match(line)
        if not m:
            continue
        lvl = int(m.group(1))
        tag = m.group(3).upper()
        val = (m.group(4) or "").strip()
        if lvl == 0:
            if tag == "HEAD":
                in_head = True
                in_gedc = False
                continue
            if in_head:
                break
        elif in_head:
            if lvl == 1:
                in_gedc = (tag == "GEDC")
            elif lvl == 2 and in_gedc and tag == "VERS":
                return val.startswith("7.")
    return False


def _unescape_ged_val(val: str, is_v7: bool) -> str:
    if is_v7:
        return val[1:] if val.startswith("@@") else val
    return val.replace("@@", "@")


def _parse_gedcom_records(ged_text: str) -> list[dict[str, Any]]:
    raw_lines = ged_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    is_v7 = _detect_ged_v7(raw_lines)
    records: list[dict[str, Any]] = []
    stack: list[dict[str, Any]] = []
    for raw_line in raw_lines:
        line = raw_line.lstrip("\ufeff")
        if not line.strip():
            continue
        m = _GED_LINE_RE.match(line)
        if not m:
            continue
        lvl = int(m.group(1))
        xref = m.group(2) or ""
        tag = m.group(3).upper()
        raw_val = m.group(4) if m.group(4) is not None else ""
        val = _unescape_ged_val(raw_val, is_v7)
        if tag == "CONT" and stack and lvl > stack[-1]["level"]:
            stack[-1]["value"] = stack[-1]["value"] + "\n" + val
            continue
        if tag == "CONC" and stack and lvl > stack[-1]["level"]:
            stack[-1]["value"] = stack[-1]["value"] + val
            continue
        node: dict[str, Any] = {
            "level": lvl,
            "xref": xref,
            "tag": tag,
            "value": val,
            "children": [],
        }
        while stack and stack[-1]["level"] >= lvl:
            stack.pop()
        if lvl == 0:
            records.append(node)
        elif stack:
            stack[-1]["children"].append(node)
        stack.append(node)
    return records


def _ged_child_val(node: dict[str, Any], tag: str) -> str:
    for ch in node["children"]:
        if ch["tag"] == tag:
            return str(ch["value"] or "")
    return ""


def _ged_children(node: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    return [ch for ch in node["children"] if ch["tag"] == tag]


def verify_gedcom_privacy(
    ged_text: str,
    people: list[dict],
    sources: dict[str, dict],
    rules: dict,
    *,
    label: str = "export.ged",
) -> list[str]:
    """Return privacy violation errors for a generated GEDCOM string (used by both --verify-html and tools/gedcom.py)."""
    errors: list[str] = []
    ctx = _collect_privacy_context(people, sources, rules)
    by_id = ctx["by_id"]
    living_ids = ctx["living_ids"]
    child_ids = ctx["child_ids"]
    living_non_child_ids = ctx["living_non_child_ids"]
    living_cutoff = ctx["living_cutoff_year"]

    if "private_archive" in ged_text.lower():
        errors.append(f"[{label}] GEDCOM references private_archive")
    for cp in ctx["forbidden_child_assets"]:
        if cp in ged_text:
            errors.append(f"[{label}] GEDCOM leaks child photo path {cp!r}")
    for sid in ctx["private_sids"]:
        s_obj = sources.get(sid) or {}
        for needle in (sid, s_obj.get("url"), s_obj.get("local_file")):
            if needle and str(needle).strip() and str(needle).strip() in ged_text:
                if needle == sid and not re.search(rf"(?<![A-Za-z0-9_]){re.escape(sid)}(?![A-Za-z0-9_])", ged_text):
                    continue
                errors.append(f"[{label}] GEDCOM leaks private source reference {needle!r}")

    if ctx["child_id_re"] and ctx["child_id_re"].search(ged_text):
        errors.append(f"[{label}] GEDCOM leaks raw under-13 person id")
    if ctx["living_dob_re"] and ctx["living_dob_re"].search(ged_text):
        errors.append(f"[{label}] GEDCOM leaks living person's exact DOB")

    # Strip GEDCOM @XREF@ tokens before scanning for email/phone/zip across lines
    ged_no_xrefs = _GED_XREF_RE.sub(" ", ged_text)
    if "@" in ged_no_xrefs and EMAIL_RE.search(ged_no_xrefs):
        errors.append(f"[{label}] GEDCOM contains email address")
    if PHONE_RE.search(ged_no_xrefs):
        errors.append(f"[{label}] GEDCOM contains phone number")
    if ZIP_RE.search(ged_no_xrefs):
        errors.append(f"[{label}] GEDCOM contains ZIP code")

    records = _parse_gedcom_records(ged_text)
    for rec in records:
        for sp, sv in _iter_strings(rec, rec.get("tag", "REC")):
            sv_clean = _GED_XREF_RE.sub(" ", sv)
            if "@" in sv_clean and EMAIL_RE.search(sv_clean):
                errors.append(f"[{label}] GEDCOM {sp} contains email address")
                break
    sour_by_xref: dict[str, dict[str, Any]] = {r["xref"]: r for r in records if r["tag"] == "SOUR" and r["xref"]}

    people_by_folded_name: dict[str, list[dict]] = {}
    for p in people:
        if isinstance(p, dict) and p.get("name"):
            fn = fold(_PAREN_STRIP_RE.sub("", str(p["name"])).strip())
            if fn:
                people_by_folded_name.setdefault(fn, []).append(p)

    indi_status_by_xref: dict[str, str] = {}
    for rec in records:
        if rec["tag"] != "INDI":
            continue
        xref = rec["xref"] or "?"
        raw_name = _ged_child_val(rec, "NAME").replace("/", " ")
        clean_name = re.sub(r"\s+", " ", raw_name).strip()
        fn = fold(clean_name)

        has_deat = bool(_ged_children(rec, "DEAT") or _ged_children(rec, "BURI"))
        birt_nodes = _ged_children(rec, "BIRT")
        birt_date = _ged_child_val(birt_nodes[0], "DATE") if birt_nodes else ""
        birt_year = extract_year(birt_date)

        matched_p: dict | None = None
        for ref_tag in ("REFN", "_ID", "UID"):
            rv = _ged_child_val(rec, ref_tag).strip()
            if rv in by_id:
                matched_p = by_id[rv]
                break
        if matched_p is None and fn in people_by_folded_name:
            cands = people_by_folded_name[fn]
            if len(cands) == 1:
                matched_p = cands[0]
            else:
                # Disambiguate same-name deceased vs living using DEAT/BURI or pre-cutoff BIRT year
                if has_deat or (birt_year is not None and birt_year < living_cutoff):
                    matched_p = next((c for c in cands if c["id"] not in living_ids and c["id"] not in child_ids), cands[0])
                else:
                    matched_p = next((c for c in cands if c["id"] in living_ids or c["id"] in child_ids), cands[0])

        is_child = bool(matched_p and matched_p["id"] in child_ids)
        is_living = bool(
            matched_p and matched_p["id"] in living_non_child_ids
        ) or (
            matched_p is None and not has_deat and birt_year is not None and birt_year >= living_cutoff
        )

        if is_child:
            indi_status_by_xref[xref] = "child"
            allowed_child_tags = {"NAME", "FAMC"}
            for ch in rec["children"]:
                if ch["tag"] not in allowed_child_tags:
                    errors.append(f"[{label}] Under-13 INDI {xref} ({clean_name}) contains forbidden tag {ch['tag']}")
            continue

        if not is_living:
            indi_status_by_xref[xref] = "deceased"
            # Verify no living/under-13 person's name is embedded in a deceased relative's NAME fields
            living_names_for_check = ctx["living_or_child_summary_names"]
            if living_names_for_check:
                for n_node in _ged_children(rec, "NAME"):
                    n_val = re.sub(r"\s+", " ", str(n_node.get("value") or "").replace("/", " ")).strip()
                    leaked = find_living_name_mentions(n_val, living_names_for_check, own_name=n_val)
                    if leaked:
                        errors.append(
                            f"[{label}] Deceased INDI {xref} ({clean_name}) NAME leaks living person name {leaked[0]!r}"
                        )
            continue

        indi_status_by_xref[xref] = "living"
        pid = matched_p["id"] if matched_p else xref
        for ch in rec["children"]:
            if ch["tag"] in ("DEAT", "BURI", "RESI", "ADDR", "EMAIL", "PHON", "NOTE", "OBJE"):
                errors.append(f"[{label}] Living INDI {xref} ({pid}) contains forbidden tag {ch['tag']}")
            elif ch["tag"] == "REFN" and matched_p and ch["value"].strip() == matched_p["id"]:
                errors.append(f"[{label}] Living INDI {xref} ({pid}) leaks raw people.json id in REFN")

        if birt_date and (MONTH_RE.search(birt_date) or _has_exact_dob(birt_date)):
            errors.append(f"[{label}] Living INDI {xref} ({pid}) BIRT.DATE leaks month/day ({birt_date!r})")
        birt_plac = _ged_child_val(birt_nodes[0], "PLAC").strip() if birt_nodes else ""
        if birt_plac and not validate_living_career_place(birt_plac, rules):
            errors.append(f"[{label}] Living INDI {xref} ({pid}) BIRT.PLAC={birt_plac!r} leaks precision")

        raw_towns = ctx["living_towns_by_pid"].get(pid, [])
        town_re = _compile_word_alt_re(set(raw_towns)) if raw_towns else None
        if town_re and birt_plac and town_re.search(birt_plac):
            errors.append(f"[{label}] Living INDI {xref} ({pid}) BIRT.PLAC={birt_plac!r} leaks stripped town")

        for tag in ("OCCU", "EDUC"):
            for item in _ged_children(rec, tag):
                dt = _ged_child_val(item, "DATE").strip()
                if dt and _has_exact_dob(dt):
                    errors.append(f"[{label}] Living INDI {xref} ({pid}) {tag}.DATE leaks exact month/day ({dt!r})")
                pl = _ged_child_val(item, "PLAC").strip()
                if pl and not validate_living_career_place(pl, rules):
                    errors.append(f"[{label}] Living INDI {xref} ({pid}) {tag}.PLAC={pl!r} leaks precision")
                for sp, sv in _iter_strings(item, f"{xref}.{tag}"):
                    if _has_exact_dob(sv):
                        errors.append(f"[{label}] Living INDI {xref} ({pid}) {tag} leaks exact date ({sv!r})")
                    for pii_msg in check_living_pii_text(sv, f"{label}:{xref}.{tag}", rules):
                        errors.append(f"[{label}] Living PII leak in {pii_msg}")
                    if town_re and town_re.search(sv):
                        errors.append(f"[{label}] Living INDI {xref} ({pid}) {tag} leaks stripped town ({sv!r})")

        for s_ref in _ged_children(rec, "SOUR"):
            s_xref = s_ref["value"].strip()
            s_rec = sour_by_xref.get(s_xref)
            if s_rec:
                titl = _ged_child_val(s_rec, "TITL").strip()
                if titl:
                    if _has_exact_dob(titl):
                        errors.append(f"[{label}] Living INDI {xref} ({pid}) cites source {s_xref} with exact DOB ({titl!r})")
                    for pii_msg in check_living_pii_text(titl, f"{label}:{s_xref}.TITL", rules):
                        errors.append(f"[{label}] Living source PII leak in {pii_msg}")
                    if town_re and town_re.search(titl):
                        errors.append(f"[{label}] Living INDI {xref} ({pid}) cites source {s_xref} leaking town ({titl!r})")

    for rec in records:
        if rec["tag"] != "FAM":
            continue
        fx = rec["xref"] or "?"
        husb = _ged_child_val(rec, "HUSB").strip()
        wife = _ged_child_val(rec, "WIFE").strip()
        has_living_spouse = indi_status_by_xref.get(husb) in ("living", "child") or indi_status_by_xref.get(wife) in ("living", "child")
        if not has_living_spouse:
            continue
        for marr in _ged_children(rec, "MARR"):
            mdt = _ged_child_val(marr, "DATE").strip()
            mpl = _ged_child_val(marr, "PLAC").strip()
            if mdt and _has_exact_dob(mdt):
                errors.append(f"[{label}] Living FAM {fx} MARR.DATE leaks exact month/day ({mdt!r})")
            if mpl and not validate_living_career_place(mpl, rules):
                errors.append(f"[{label}] Living FAM {fx} MARR.PLAC={mpl!r} leaks precision")
        for note in _ged_children(rec, "NOTE"):
            nv = note["value"]
            if nv:
                for pii_msg in check_living_pii_text(nv, f"{label}:{fx}.NOTE", rules):
                    errors.append(f"[{label}] Living FAM PII leak in {pii_msg}")

    return errors


def verify_html_and_exports(
    data_dir: pathlib.Path,
    *,
    html_path: pathlib.Path | None = None,
    exports_dir: pathlib.Path | None = None,
    gedcom_paths: list[pathlib.Path] | None = None,
    public_dir: pathlib.Path | None = None,
) -> tuple[list[str], list[str]]:
    """Return (errors, checked_targets). Fails closed if required HTML target is missing."""
    data_dir = pathlib.Path(data_dir).resolve()
    if exports_dir is not None:
        exp_dir = pathlib.Path(exports_dir).resolve()
    elif html_path is not None:
        exp_dir = pathlib.Path(html_path).resolve().parent
    else:
        exp_dir = data_dir

    target_html = pathlib.Path(html_path).resolve() if html_path is not None else (exp_dir / "explorer.html")
    checked_targets: list[str] = []
    errors: list[str] = []

    if not target_html.is_file():
        return [f"Missing required compiled HTML target: {target_html}"], checked_targets

    people_path = data_dir / "people.json"
    sources_path = data_dir / "sources.json"
    if not people_path.is_file() or not sources_path.is_file():
        return [f"Missing people.json or sources.json in {data_dir}"], checked_targets

    _, rules = load_site_and_rules(data_dir)
    people = json.loads(people_path.read_text(encoding="utf-8"))
    sources = json.loads(sources_path.read_text(encoding="utf-8"))
    if not isinstance(people, list) or not isinstance(sources, dict):
        return [f"Invalid people.json or sources.json structure in {data_dir}"], checked_targets

    ctx = _collect_privacy_context(people, sources, rules)

    # 1. Compiled explorer.html payload D
    checked_targets.append(str(target_html))
    _, payload = _extract_explorer_payload(target_html, errors)
    dn: dict[str, dict] = {}
    if payload is not None:
        dn = payload.get("N") or {}
        ds = payload.get("S") or {}
        dg = payload.get("G") or []
        dth = payload.get("TH") or []
        da = payload.get("A")
        dst = payload.get("ST")
        drq = payload.get("RQ")
        dpl = payload.get("PL")
        d_place_ll = payload.get("place_ll")

        for pid in ctx["living_non_child_ids"]:
            if pid in dn:
                _check_living_person_node(pid, dn[pid], ctx["by_id"][pid], ctx, rules, "explorer.html:D.N", errors)

        for pid in ctx["child_ids"]:
            if pid in dn:
                _check_child_person_node(pid, dn[pid], "explorer.html:D.N", errors)

        child_photos = ctx["forbidden_child_assets"]
        for pid, node in dn.items():
            if not isinstance(node, dict):
                continue
            if node.get("img") in child_photos:
                errors.append(f"[explorer.html:D.N] {pid}.img leaks child photo {node['img']!r}")
            for m in node.get("med") or ():
                if isinstance(m, dict) and m.get("u") in child_photos:
                    errors.append(f"[explorer.html:D.N] {pid}.med leaks child photo {m['u']!r}")
            if pid not in ctx["living_ids"] and pid not in ctx["child_ids"] and ctx["living_dob_re"]:
                for fld in ("no", "no_es"):
                    for note in node.get(fld) or ():
                        if isinstance(note, str) and ctx["living_dob_re"].search(note):
                            errors.append(f"[explorer.html:D.N] {pid}.{fld} leaks living person's exact DOB")
        for g in dg:
            if isinstance(g, dict):
                if g.get("u") in child_photos or g.get("eu") in child_photos:
                    errors.append(f"[explorer.html:D.G] Gallery leaks child photo {g.get('u')!r}")
                if g.get("i") in ctx["child_ids"]:
                    errors.append(f"[explorer.html:D.G] Gallery item references under-13 id {g['i']!r}")
                if "private_archive" in (str(g.get("u") or "") + str(g.get("eu") or "") + str(g.get("t") or "")).lower():
                    errors.append(f"[explorer.html:D.G] Gallery item references private_archive: {g.get('u')!r}")
        for th in dth:
            if th in child_photos or ("thumbs/" + _EXT_SUB_RE.sub(".jpg", str(th))) in child_photos or "private_archive" in str(th).lower():
                errors.append(f"[explorer.html:D.TH] Thumb manifest leaks forbidden asset {th!r}")

        _check_sources_map(ds, ctx, rules, "explorer.html:D.S", errors)
        _check_place_ll_map(d_place_ll, ctx, "explorer.html:D.place_ll", errors)
        if isinstance(dpl, dict):
            living_only_towns = ctx["living_only_stripped_towns"]
            for u_k, pm_v in dpl.items():
                if u_k in child_photos or "private_archive" in str(u_k).lower():
                    errors.append(f"[explorer.html:D.PL] Place media leaks forbidden asset {u_k!r}")
                if isinstance(pm_v, dict) and pm_v.get("p") and living_only_towns:
                    first_seg = fold(str(pm_v["p"]).split(",")[0].strip())
                    if first_seg in living_only_towns:
                        errors.append(f"[explorer.html:D.PL] Place media {u_k!r} leaks living-only town {pm_v['p']!r}")

        if da is not None:
            _check_annotations_payload(da, dn, ctx, "explorer.html:D.A", errors)
        if dst is not None:
            _check_stories_payload(dst, ctx, "explorer.html:D.ST", errors)
        if drq is not None:
            _check_research_payload(drq, ctx, rules, "explorer.html:D.RQ", errors)
        dov = payload.get("OV")
        if isinstance(dov, list):
            for ov in dov:
                if isinstance(ov, dict):
                    ovu = str(ov.get("url") or "")
                    if ovu in child_photos or "private_archive" in ovu.lower():
                        errors.append(f"[explorer.html:D.OV] Map overlay leaks forbidden asset {ovu!r}")

    # 2. index.html fallback cards
    index_path = exp_dir / "index.html"
    if index_path.is_file():
        checked_targets.append(str(index_path))
        _check_index_html(index_path, ctx, errors)

    # 3. login.html
    login_path = exp_dir / "login.html"
    if login_path.is_file():
        checked_targets.append(str(login_path))
        if "private_archive" in login_path.read_text(encoding="utf-8").lower():
            errors.append(f"[{login_path.name}] References private_archive")

    # 4. child_photos.txt
    child_txt_path = exp_dir / "child_photos.txt"
    listed_child_photos: set[str] = set()
    if child_txt_path.is_file():
        checked_targets.append(str(child_txt_path))
        raw_cp = child_txt_path.read_text(encoding="utf-8")
        if "private_archive" in raw_cp.lower():
            errors.append("[child_photos.txt] References private_archive")
        listed_child_photos = {line.strip() for line in raw_cp.splitlines() if line.strip()}
        for rel in sorted(ctx["local_child_photos"]):
            if rel not in listed_child_photos:
                errors.append(f"[child_photos.txt] Missing local child photo {rel!r}")

    # 5. api/_*.json
    api_dir = exp_dir / "api"
    if api_dir.is_dir():
        tree_p = api_dir / "_tree_data.json"
        if tree_p.is_file():
            checked_targets.append(str(tree_p))
            raw_td = tree_p.read_text(encoding="utf-8")
            if "private_archive" in raw_td.lower():
                errors.append("[api/_tree_data.json] References private_archive")
            td = json.loads(raw_td)
            api_n = td.get("N") or {}
            for pid in ctx["living_non_child_ids"]:
                if pid in api_n:
                    _check_living_person_node(pid, api_n[pid], ctx["by_id"][pid], ctx, rules, "api/_tree_data.json:N", errors)
            for pid in ctx["child_ids"]:
                if pid in api_n:
                    _check_child_person_node(pid, api_n[pid], "api/_tree_data.json:N", errors)
            for pid, node in api_n.items():
                if not isinstance(node, dict):
                    continue
                if node.get("img") in ctx["forbidden_child_assets"]:
                    errors.append(f"[api/_tree_data.json:N] {pid}.img leaks child photo {node['img']!r}")
                for m in node.get("med") or ():
                    if isinstance(m, dict) and m.get("u") in ctx["forbidden_child_assets"]:
                        errors.append(f"[api/_tree_data.json:N] {pid}.med leaks child photo {m['u']!r}")
                if pid not in ctx["living_ids"] and pid not in ctx["child_ids"] and ctx["living_dob_re"]:
                    for fld in ("no", "no_es"):
                        for note in node.get(fld) or ():
                            if isinstance(note, str) and ctx["living_dob_re"].search(note):
                                errors.append(f"[api/_tree_data.json:N] {pid}.{fld} leaks living person's exact DOB")
            _check_sources_map(td.get("S"), ctx, rules, "api/_tree_data.json:S", errors)
            _check_place_ll_map(td.get("place_ll"), ctx, "api/_tree_data.json:place_ll", errors)
            if td.get("RQ") is not None:
                _check_research_payload(td["RQ"], ctx, rules, "api/_tree_data.json:RQ", errors)

        ann_p = api_dir / "_annotations.json"
        if ann_p.is_file():
            checked_targets.append(str(ann_p))
            raw_ann = ann_p.read_text(encoding="utf-8")
            if "private_archive" in raw_ann.lower():
                errors.append("[api/_annotations.json] References private_archive")
            _check_annotations_payload(json.loads(raw_ann), dn, ctx, "api/_annotations.json", errors)

        stories_p = api_dir / "_stories.json"
        if stories_p.is_file():
            checked_targets.append(str(stories_p))
            raw_st = stories_p.read_text(encoding="utf-8")
            if "private_archive" in raw_st.lower():
                errors.append("[api/_stories.json] References private_archive")
            _check_stories_payload(json.loads(raw_st), ctx, "api/_stories.json", errors)

        research_p = api_dir / "_research.json"
        if research_p.is_file():
            checked_targets.append(str(research_p))
            raw_rq = research_p.read_text(encoding="utf-8")
            if "private_archive" in raw_rq.lower():
                errors.append("[api/_research.json] References private_archive")
            _check_research_payload(json.loads(raw_rq), ctx, rules, "api/_research.json", errors)

        for opt_name in ("_config.json", "_privacy.json"):
            opt_p = api_dir / opt_name
            if opt_p.is_file():
                checked_targets.append(str(opt_p))
                if "private_archive" in opt_p.read_text(encoding="utf-8").lower():
                    errors.append(f"[api/{opt_name}] References private_archive")

    # 6. public/ directory (child photos + thumbs + private_archive)
    resolved_pub: pathlib.Path | None = None
    if public_dir is not None:
        resolved_pub = pathlib.Path(public_dir).resolve()
        if not resolved_pub.is_dir():
            errors.append(f"Missing specified public directory: {resolved_pub}")
            resolved_pub = None
    elif (exp_dir / "public").is_dir():
        resolved_pub = (exp_dir / "public").resolve()

    if resolved_pub is not None:
        checked_targets.append(str(resolved_pub))
        for rel in sorted(ctx["local_child_photos"] | listed_child_photos):
            thumb_rel = "thumbs/" + _EXT_SUB_RE.sub(".jpg", rel)
            for cand_rel in (rel, thumb_rel):
                cand = (resolved_pub / cand_rel).resolve()
                try:
                    cand.relative_to(resolved_pub)
                except ValueError:
                    continue
                if cand.exists():
                    errors.append(f"[{resolved_pub.name}] Child photo asset leaked on disk: {cand_rel}")
        pub_idx = resolved_pub / "index.html"
        if pub_idx.is_file():
            pub_html = pub_idx.read_text(encoding="utf-8")
            if "private_archive" in pub_html.lower():
                errors.append(f"[{resolved_pub.name}/index.html] References private_archive")
            for cp in ctx["forbidden_child_assets"]:
                if cp in pub_html:
                    errors.append(f"[{resolved_pub.name}/index.html] Leaks child photo {cp!r}")

    # 7. GEDCOM exports (explicit + auto-discovered *.ged in exports_dir)
    ged_targets: list[pathlib.Path] = []
    seen_ged: set[pathlib.Path] = set()
    for gp in gedcom_paths or ():
        rgp = pathlib.Path(gp).resolve()
        if not rgp.is_file():
            errors.append(f"Missing specified GEDCOM export: {rgp}")
            continue
        if rgp not in seen_ged:
            seen_ged.add(rgp)
            ged_targets.append(rgp)
    for gp in sorted(exp_dir.glob("*.ged")):
        rgp = gp.resolve()
        if rgp not in seen_ged:
            seen_ged.add(rgp)
            ged_targets.append(rgp)

    for gp in ged_targets:
        checked_targets.append(str(gp))
        ged_text = _decode_gedcom_bytes(gp.read_bytes())
        errors.extend(
            verify_gedcom_privacy(
                ged_text,
                people,
                sources,
                rules,
                label=gp.name,
            )
        )

    return errors, checked_targets
