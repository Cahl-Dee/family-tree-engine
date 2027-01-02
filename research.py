#!/usr/bin/env python3
"""100x-faster SQLite+FTS5 genealogy research, cross-match, planning & batch-capture CLI.

Core commands:
  python3 research.py search <query>       # <1 ms FTS5 search across all 3,500+ entities & logs
  python3 research.py check-log <query>    # <1 ms ruled-out, negative-archive & log pre-check
  python3 research.py person <id-or-name>  # Complete dossier + matching unlinked local files
  python3 research.py sql "<SELECT ...>"   # Arbitrary <1 ms SQL over the full genealogy graph
  python3 research.py stats                # Instant full-tree dashboard & gap metrics
  python3 research.py handoff              # Compact <500-token session handoff snapshot
  python3 research.py queue [--direct]     # Prioritized probable links, brick walls & archive windows
  python3 research.py reconcile            # Cross-match people.json vs local scans, Ancestry & maternal exports
  python3 research.py plan [filters]       # Generate archive search URLs & parallel research shards
  python3 research.py apply <patch.json>   # Transactional, privacy-safe batch capture into JSON/ledger/log
  python3 research.py audit / fix-links / verify / index / bench
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import time
from typing import Any
from urllib.parse import quote_plus

# Allow global `--data DIR` anywhere on the command line before research_index binds ROOT/DB_PATH.
for _i, _arg in enumerate(sys.argv[1:], start=1):
    if _arg == "--data" and _i + 1 < len(sys.argv):
        os.environ["FAMILY_TREE_DATA"] = sys.argv[_i + 1]
        break
    if _arg.startswith("--data="):
        os.environ["FAMILY_TREE_DATA"] = _arg.split("=", 1)[1]
        break

import research_index as ri

DEFAULT_THRESHOLD_KM = 50.0


def _mig():
    import migrations
    return migrations


def _bottlenecks():
    import bottlenecks
    return bottlenecks


def _load_bottlenecks_for_dir(data_dir: pathlib.Path, **kwargs: Any) -> tuple[dict[str, Any], dict[str, dict]]:
    from privacy_rules import load_site_and_rules
    p_path = data_dir / "people.json"
    if not p_path.exists():
        sys.exit(f"Missing people.json in {data_dir}")
    people = json.loads(p_path.read_text(encoding="utf-8"))
    s_path = data_dir / "sources.json"
    sources = json.loads(s_path.read_text(encoding="utf-8")) if s_path.exists() else {}
    site, rules = load_site_and_rules(data_dir)
    l_path = data_dir / "research_ledger.json"
    ledger = json.loads(l_path.read_text(encoding="utf-8")) if l_path.exists() else {}
    oq_path = data_dir / "OPEN_QUESTIONS.md"
    oq_text = oq_path.read_text(encoding="utf-8", errors="replace") if oq_path.exists() else ""
    res = _bottlenecks().analyze_bottlenecks(
        people,
        sources,
        site,
        rules,
        ledger,
        oq_text,
        **kwargs,
    )
    by_id = {p["id"]: p for p in people if isinstance(p, dict) and p.get("id")}
    return res, by_id


def _geocoder():
    from geocoder import Geocoder
    return Geocoder(ROOT, _RULES)

from privacy_rules import (
    _MON_NAMES,
    BARE_COUNTRIES_FOLD,
    CA_PROVS_FOLD,
    CONFIDENCE_VALUES,
    DEFAULT_HIDDEN_PREFIXES,
    DEFAULT_HIDDEN_TITLE_SUBS,
    EMAIL_RE,
    HEALTH_RE,
    MONTH_DAY_RE,
    MONTH_RE,
    NUMERIC_DOB_RE,
    PHONE_RE,
    STREET_RE,
    TOWN_US_RE,
    UK_REGIONS_FOLD,
    US_COUNTRIES_FOLD,
    US_ST_FOLD,
    ZIP_RE,
    build_city_leak_re,
    build_extra_region_states,
    is_child_person,
    is_living_privacy as _pr_is_living,
)
ROOT = ri.ROOT
_SITE = ri._SITE
_RULES = ri._RULES

# Precompiled regexes & cached privacy-rule structures (avoid recompiling per field/person)
_SPLIT_NAME_RE = re.compile(r"\([^)]*\)|\"[^\"]*\"")
_SQL_READONLY_RE = re.compile(r"^(SELECT|WITH|PRAGMA|EXPLAIN)\b", re.I)
_SQL_UNSAFE_RE = re.compile(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|ATTACH|DETACH)\b", re.I)

_CLEAN_SITE_TITLES = _RULES.get("clean_site_titles") or {}
_HIDDEN_SITE_SOURCES = frozenset(_RULES.get("hidden_site_sources") or ())
from privacy_rules import (
    check_living_pii_text as _pr_check_living_pii_text,
    is_private_site_source as _pr_is_private_site_source,
    validate_living_career_place as _pr_validate_living_career_place,
)


def is_private_site_source(sid: str, title: str = "") -> bool:
    return _pr_is_private_site_source(sid, title, _RULES)


def is_living_privacy(p: dict) -> bool:
    return _pr_is_living(p, _RULES)


def validate_living_career_place(place: str) -> bool:
    return _pr_validate_living_career_place(place, _RULES)


def check_living_pii_text(text: str, label: str) -> list[str]:
    return _pr_check_living_pii_text(text, label, _RULES)


def validate_careers_news_person(p: dict[str, Any], sources: dict[str, dict], root: pathlib.Path = ROOT) -> list[str]:
    careers = p.get("careers")
    education = p.get("education")
    news = p.get("news")
    if not careers and not education and not news:
        return []
    errs: list[str] = []
    pid = p.get("id", "?")
    child = is_child_person(p)
    lv = is_living_privacy(p)

    if child:
        errs.append(f"Privacy violation: child/under13 person {pid} cannot have careers, education, or news")

    for idx, c in enumerate(careers or ()):
        if not isinstance(c, dict) or not str(c.get("role") or "").strip():
            errs.append(f"{pid}.careers[{idx}]: missing non-empty 'role'")
            continue
        if c.get("confidence") not in CONFIDENCE_VALUES:
            errs.append(f"{pid}.careers[{idx}]: invalid confidence {c.get('confidence')!r}")
        src = c.get("source")
        if not src or not isinstance(src, str):
            errs.append(f"{pid}.careers[{idx}]: missing required 'source'")
        elif src not in sources:
            errs.append(f"{pid}.careers[{idx}]: unknown source {src!r}")
        else:
            sdata = sources[src]
            if is_private_site_source(src, sdata.get("title", "")):
                errs.append(f"{pid}.careers[{idx}]: private source {src!r} is forbidden")
            if "private_archive" in (sdata.get("url") or "").lower() or "private_archive" in (sdata.get("local_file") or "").lower():
                errs.append(f"{pid}.careers[{idx}]: source {src!r} references private_archive")
        if lv:
            pl = (c.get("place") or "").strip()
            if pl and not validate_living_career_place(pl):
                errs.append(f"Privacy violation: living {pid}.careers[{idx}].place={pl!r} must be State/Region, Country or bare Country")
            for fld in ("role", "org", "place", "summary"):
                val = str(c.get(fld) or "")
                for msg in check_living_pii_text(val, f"{pid}.careers[{idx}].{fld}"):
                    errs.append(f"Privacy violation: living {msg} ({val!r})")

    for idx, ed in enumerate(education or ()):
        if not isinstance(ed, dict) or not str(ed.get("school") or "").strip():
            errs.append(f"{pid}.education[{idx}]: missing non-empty 'school'")
            continue
        if ed.get("confidence") not in CONFIDENCE_VALUES:
            errs.append(f"{pid}.education[{idx}]: invalid confidence {ed.get('confidence')!r}")
        src = ed.get("source")
        if not src or not isinstance(src, str):
            errs.append(f"{pid}.education[{idx}]: missing required 'source'")
        elif src not in sources:
            errs.append(f"{pid}.education[{idx}]: unknown source {src!r}")
        else:
            sdata = sources[src]
            if is_private_site_source(src, sdata.get("title", "")):
                errs.append(f"{pid}.education[{idx}]: private source {src!r} is forbidden")
            if "private_archive" in (sdata.get("url") or "").lower() or "private_archive" in (sdata.get("local_file") or "").lower():
                errs.append(f"{pid}.education[{idx}]: source {src!r} references private_archive")
        if lv:
            pl = (ed.get("place") or "").strip()
            if pl and not validate_living_career_place(pl):
                errs.append(f"Privacy violation: living {pid}.education[{idx}].place={pl!r} must be State/Region, Country or bare Country")
            for fld in ("school", "program", "place", "summary"):
                val = str(ed.get(fld) or "")
                for msg in check_living_pii_text(val, f"{pid}.education[{idx}].{fld}"):
                    errs.append(f"Privacy violation: living {msg} ({val!r})")

    for idx, nw in enumerate(p.get("news") or []):
        if not isinstance(nw, dict) or not str(nw.get("title") or "").strip():
            errs.append(f"{pid}.news[{idx}]: missing non-empty 'title'")
            continue
        if nw.get("confidence") not in CONFIDENCE_VALUES:
            errs.append(f"{pid}.news[{idx}]: invalid confidence {nw.get('confidence')!r}")
        src = nw.get("source")
        if not src or not isinstance(src, str):
            errs.append(f"{pid}.news[{idx}]: missing required 'source'")
        elif src not in sources:
            errs.append(f"{pid}.news[{idx}]: unknown source {src!r}")
        else:
            sdata = sources[src]
            if is_private_site_source(src, sdata.get("title", "")):
                errs.append(f"{pid}.news[{idx}]: private source {src!r} is forbidden")
            if "private_archive" in (sdata.get("url") or "").lower() or "private_archive" in (sdata.get("local_file") or "").lower():
                errs.append(f"{pid}.news[{idx}]: source {src!r} references private_archive")
        nu = (nw.get("url") or "").strip()
        if nu:
            if "private_archive" in nu.lower():
                errs.append(f"{pid}.news[{idx}]: url references private_archive ({nu!r})")
            elif not nu.startswith(("http://", "https://", "documents/", "ancestry/media/")):
                errs.append(f"{pid}.news[{idx}]: invalid url scheme {nu!r}")
            elif nu.startswith(("documents/", "ancestry/media/")) and not (root / nu).exists():
                errs.append(f"{pid}.news[{idx}]: missing local url file {nu!r}")
        if lv:
            for fld in ("title", "publication", "summary"):
                val = str(nw.get(fld) or "")
                for msg in check_living_pii_text(val, f"{pid}.news[{idx}].{fld}"):
                    errs.append(f"Privacy violation: living {msg} ({val!r})")

    return errs


def load_json(rel: str, default: Any = None) -> Any:
    p = ROOT / rel
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def _load_folded_variants(con: sqlite3.Connection | None = None, ledger: dict | None = None) -> list[list[str]]:
    if ledger is not None:
        return [
            [ri.fold(x) for x in [canon] + list(alts)]
            for canon, alts in (ledger.get("spelling_variants") or {}).items()
        ]
    if con is not None:
        row = con.execute("SELECT val FROM meta WHERE key='__spelling_variants__'").fetchone()
        if row:
            return json.loads(row[0])
    led = load_json("research_ledger.json", {}) or {}
    return [
        [ri.fold(x) for x in [canon] + list(alts)]
        for canon, alts in (led.get("spelling_variants") or {}).items()
    ]


def expand_terms(
    query: str,
    ledger: dict | None = None,
    con: sqlite3.Connection | None = None,
    folded_groups: list[list[str]] | None = None,
) -> list[str]:
    groups = folded_groups if folded_groups is not None else _load_folded_variants(con=con, ledger=ledger)
    q = ri.fold(query).strip()
    q_toks = set(q.split())
    terms = [q]
    seen = {q}
    for group in groups:
        matched = False
        for g in group:
            if not g:
                continue
            if len(g) >= 4:
                if g in q or q in g:
                    matched = True
                    break
            elif g in q_toks or g == q:
                # Allow exact-token match for short surnames (e.g. Wu/Ng/Li/Lee/Lim, 1-2 char CJK)
                matched = True
                break
        if matched:
            for g in group:
                if g not in seen:
                    terms.append(g)
                    seen.add(g)
    # Built-in orthography expansions: German ASCII umlauts (ae/oe/ue -> a/o/u) & common Arabic transliterations
    for cand in list(terms):
        if any(dg in cand for dg in ("ae", "oe", "ue")):
            alt = cand.replace("ae", "a").replace("oe", "o").replace("ue", "u")
            if alt != cand and alt not in seen:
                terms.append(alt)
                seen.add(alt)
    if any(tok in q_toks or tok == q for tok in ("mohamed", "mohammed", "muhammad", "mohamad", "mahomed")):
        for mv in ("mohamed", "mohammed", "muhammad", "mohamad", "mahomed"):
            if mv not in seen:
                terms.append(mv)
                seen.add(mv)
    return terms


_CJK_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff\u3400-\u4dbf\uac00-\ud7af]")
_CJK_3CHAR_SURNAMES = frozenset({
    "長谷川", "小笠原", "佐々木", "五十嵐", "久保田", "宇都宮", "佐久間", "伊集院", "大河内",
})
_CJK_COMPOUND_SURNAMES = frozenset({
    "歐陽", "欧阳", "司馬", "司马", "司徒", "上官", "諸葛", "诸葛", "東方", "东方",
    "皇甫", "慕容", "宇文", "長孫", "长孙", "夏侯", "公孫", "公孙",
    "남궁", "황보", "제갈", "사공", "선우", "독고", "서문",
})
_EAST_SLAVIC_PATR_RE = re.compile(r"(?:ович|евич|ич|овна|евна|ична|івна|ївна|авіч|аўна|ұлы|қызы)$", re.I)
_PLACE_SEP_RE = re.compile(r"[,،、，]")
_VIET_SURNAMES = frozenset({
    "nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu", "vo", "dang",
    "bui", "do", "ho", "ngo", "duong", "ly", "truong", "dinh", "doan", "lam",
    "mai", "trinh", "dao", "cao", "luong", "thai", "ha", "ta",
})
_NAME_SUFFIXES = frozenset({"jr.", "sr.", "jr", "sr", "ii", "iii", "iv", "filho", "neto", "sobrinho", "junior", "júnior"})
_SURNAME_PARTICLES = frozenset({
    "di", "de", "del", "della", "dello", "degli", "da", "do", "dos", "das",
    "dela", "delos", "delas", "la", "lo", "le", "du", "des",
    "van", "von", "zu", "zum", "zur", "san", "santa", "st.",
    "al", "el", "bin", "ibn", "ben", "bint", "binti", "bat", "בן", "בת", "abu",
})
_TWO_WORD_PARTICLES = frozenset({
    ("de", "la"), ("de", "los"), ("de", "las"),
    ("van", "der"), ("van", "den"), ("van", "de"), ("van", "'t"), ("van", "het"),
    ("von", "der"), ("von", "dem"),
})


def split_name(full_name: str, name_order: str | None = None) -> tuple[str, str]:
    clean = _SPLIT_NAME_RE.sub(" ", (full_name or "").replace("\u3000", " ")).strip()
    if not clean:
        return "", ""
    # Spaceless CJK / Hangul name (e.g. 黃金山, 歐陽修, 山田太郎, 長谷川健太, 김구, 남궁민)
    if " " not in clean and _CJK_RE.search(clean) and len(clean) >= 2:
        if len(clean) >= 4 and clean[:3] in _CJK_3CHAR_SURNAMES:
            return clean[3:], clean[:3]
        if len(clean) >= 3 and clean[:2] in _CJK_COMPOUND_SURNAMES:
            return clean[2:], clean[:2]
        if len(clean) == 4 and not any("\uac00" <= c <= "\ud7af" for c in clean):
            return clean[2:], clean[:2]
        return clean[1:], clean[0]

    parts = [w for w in clean.split() if w]
    while len(parts) >= 3 and parts[-1].lower() in _NAME_SUFFIXES:
        parts.pop()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""

    if name_order:
        order = name_order
    elif _CJK_RE.search(clean) or (len(parts) >= 3 and ri.fold(parts[0]) in _VIET_SURNAMES):
        order = "family-first"
    else:
        order = (_SITE.get("name_conventions") or {}).get("default_order") or "given-first"
    if order == "family-first":
        return " ".join(parts[1:]), parts[0]

    # East Slavic / Kazakh ФИО order (e.g. "Ёжиков Фёдор Семёнович", "Назарбаев Нұрсұлтан Әбішұлы")
    if len(parts) == 3 and _EAST_SLAVIC_PATR_RE.search(parts[2]) and not _EAST_SLAVIC_PATR_RE.search(parts[1]):
        return f"{parts[1]} {parts[2]}", parts[0]
    if len(parts) == 4 and parts[3].lower() in ("oğlu", "oglu", "qızı", "qizi", "kızı", "kizi"):
        return " ".join(parts[1:]), parts[0]

    # South Indian leading initials (e.g. "S. Ramanujan" -> ("Ramanujan", ""), "A. P. J. Abdul Kalam" -> ("Abdul", "Kalam"))
    if re.match(r"^[A-Za-z]\.$", parts[0]):
        non_init = [w for w in parts if not re.match(r"^[A-Za-z]\.$", w)]
        if len(non_init) == 1:
            return non_init[0], ""
        if len(non_init) >= 2:
            parts = non_init

    # French-Canadian "dit"/"dite" surnames (e.g. Jean-Baptiste Gagnon dit Belzile -> Gagnon)
    if len(parts) >= 4 and parts[-2].lower() in ("dit", "dite"):
        return parts[0], parts[-3]

    # Spanish/Filipino "y" conjunction (e.g. Filemón Sotto y Yap -> Sotto; Marcelino de Sotto y Legazpi -> de Sotto)
    for idx in range(2, len(parts) - 1):
        if parts[idx].lower() == "y":
            s_start = idx - 1
            if s_start >= 2 and (parts[s_start - 2].lower(), parts[s_start - 1].lower()) in _TWO_WORD_PARTICLES:
                s_start -= 2
            elif s_start >= 1 and parts[s_start - 1].lower() in _SURNAME_PARTICLES:
                s_start -= 1
            return parts[0], " ".join(parts[s_start:idx])

    # Two-word or one-word surname particles (e.g. Juan de la Cruz, Giuseppe Di Marco)
    if len(parts) >= 4 and (parts[-3].lower(), parts[-2].lower()) in _TWO_WORD_PARTICLES:
        return parts[0], " ".join(parts[-3:])
    if len(parts) >= 3 and parts[-2].lower() in _SURNAME_PARTICLES:
        return parts[0], f"{parts[-2]} {parts[-1]}"

    return parts[0], parts[-1]


def _clean_full_name(full_name: str) -> str:
    return " ".join(_SPLIT_NAME_RE.sub(" ", full_name or "").split())


_ES_OBIT = "esquela OR obituario OR defuncion"
_ES_BIRTH = '"partida de nacimiento" OR "acta de nacimiento" OR bautismo OR esquela'
_AR_OBIT = "نعي OR وفاة OR obituary"
_AR_BIRTH = "ميلاد OR سجل مدني OR نعي OR birth"

_OBIT_TERMS: dict[str, str] = {
    **{c: _ES_OBIT for c in (
        "Spain", "Mexico", "Argentina", "Colombia", "Peru", "Venezuela", "Chile",
        "Cuba", "Puerto Rico", "Dominican Republic", "Ecuador", "Uruguay", "Bolivia",
        "Paraguay", "Costa Rica", "Guatemala", "Panama", "El Salvador", "Honduras", "Nicaragua",
    )},
    "France": 'necrologie OR "avis de deces"',
    "Germany": "Todesanzeige OR Traueranzeige",
    "Austria": "Todesanzeige OR Traueranzeige OR Parte",
    "Switzerland": "Todesanzeige OR necrologie",
    "Italy": 'necrologio OR "atto di morte"',
    "Brazil": "obito OR necrologio",
    "Portugal": "obito OR necrologio",
    "Poland": "nekrolog",
    "Russia": 'некролог OR "Память народа" OR "Открытый список" OR obituary',
    "Ukraine": 'некролог OR "метрична книга" OR "Память народа" OR obituary',
    "Belarus": 'некролог OR "метрическая книга" OR "Память народа" OR obituary',
    "Netherlands": "overlijdensbericht",
    "Norway": "dødsannonse OR nekrolog",
    "Sweden": "dödsannons",
    "Denmark": "dødsannonce OR nekrolog",
    "Finland": "kuolinilmoitus OR nekrologi",
    "Iceland": "minningargrein",
    "Greece": "κηδεία OR νεκρολογία OR obituary",
    "Cyprus": "κηδεία OR νεκρολογία OR obituary",
    "Serbia": "čitulja OR umrlica",
    "Croatia": "osmrtnica OR čitulja",
    "Bosnia and Herzegovina": "osmrtnica OR čitulja",
    "Bulgaria": "некролог",
    "Romania": "necrolog OR deces",
    "Turkey": "vefat OR taziye",
    "Iran": "درگذشت OR وفات OR obituary",
    "Israel": '"מודעת אבל" OR פטירה OR נפטר OR "בית עלמין" OR obituary',
    **{c: _AR_OBIT for c in ("Lebanon", "Syria", "Palestine", "Egypt", "Iraq", "Morocco", "Algeria", "Tunisia", "Jordan", "Saudi Arabia")},
    "China": "訃告 OR 讣告 OR 族譜 OR 族谱 OR obituary",
    "Taiwan": "訃告 OR 族譜 OR obituary",
    "Singapore": "訃告 OR obituary",
    "Japan": "訃報 OR 戸籍 OR 過去帳 OR 墓碑 OR obituary",
    "India": "obituary OR श्रद्धांजलि OR शोक OR वंशावली OR census",
    "Pakistan": "obituary OR انتقال OR وفات OR شجرہ",
    "Bangladesh": "obituary OR শোক OR মৃত্যু OR বংশলতিকা",
    "Sri Lanka": "obituary OR genealogy OR census",
    "Nepal": "obituary OR वंशावली OR श्रद्धांजलि",
    "South Korea": "부고 OR 족보 OR obituary",
    "North Korea": "부고 OR 족보 OR obituary",
    "Vietnam": '"cáo phó" OR "gia phả" OR obituary',
}

_BIRTH_CIVIL_TERMS: dict[str, str] = {
    **{c: _ES_BIRTH for c in (
        "Spain", "Mexico", "Argentina", "Colombia", "Peru", "Venezuela", "Chile",
        "Cuba", "Puerto Rico", "Dominican Republic", "Ecuador", "Uruguay", "Bolivia",
        "Paraguay", "Costa Rica", "Guatemala", "Panama", "El Salvador", "Honduras", "Nicaragua",
    )},
    "Italy": '"atto di nascita" OR stato civile OR necrologio',
    "France": '"acte de naissance" OR etat civil OR necrologie',
    "Germany": "Standesamt OR Kirchenbuch OR Todesanzeige",
    "Austria": "Matriken OR Standesamt OR Todesanzeige",
    "Poland": "urodzenia OR akt urodzenia OR nekrolog",
    "Russia": '"метрическая книга" OR "ревизская сказка" OR "Память народа" OR birth',
    "Ukraine": '"метрична книга" OR "сповідний розпис" OR "Память народа" OR birth',
    "Belarus": '"метрическая книга" OR "ревизская сказка" OR "Память народа" OR birth',
    "Brazil": "nascimento OR certidao OR obito",
    "Portugal": "batismo OR nascimento OR obito",
    "Norway": "kirkebok OR folketelling OR dødsannonse",
    "Sweden": "kyrkbok OR husförhörslängd OR dödsannons",
    "Denmark": "kirkebog OR folketælling OR dødsannonce",
    "Finland": "kirkonkirja OR kastetut OR kuolinilmoitus",
    "Iceland": "manntal OR minningargrein",
    "Greece": "ληξιαρχείο OR βάπτιση OR γενεαλογία",
    "Cyprus": "ληξιαρχείο OR βάπτιση OR genealogy",
    "Serbia": '"matične knjige" OR čitulja',
    "Croatia": '"matične knjige" OR osmrtnica',
    "Bulgaria": "метрична книга OR некролог",
    "Romania": '"starea civilă" OR necrolog',
    "Turkey": "nüfus OR vefat",
    "Iran": "تولد OR درگذشت",
    "Israel": 'לידה OR פטירה OR "מודעת אבל" OR גנאלוגיה OR genealogy',
    **{c: _AR_BIRTH for c in ("Lebanon", "Syria", "Palestine", "Egypt", "Iraq", "Morocco", "Algeria", "Tunisia", "Jordan", "Saudi Arabia")},
    "China": "族譜 OR 族谱 OR 籍貫 OR census OR obituary",
    "Taiwan": "族譜 OR 戶籍 OR obituary",
    "Japan": "戸籍 OR 除籍 OR 過去帳 OR 家系図 OR 出身",
    "India": "वंशावली OR जन्म OR census OR genealogy OR obituary",
    "Pakistan": "شجرہ OR پیدائش OR census OR genealogy OR obituary",
    "Bangladesh": "বংশলতিকা OR জন্ম OR census OR genealogy OR obituary",
    "Sri Lanka": "birth OR census OR genealogy OR obituary",
    "Nepal": "वंशावली OR जन्म OR genealogy OR obituary",
    "South Korea": "출생 OR 족보 OR 본관",
    "North Korea": "출생 OR 족보 OR 본관",
    "Vietnam": '"gia phả" OR sinh OR "cáo phó"',
}


def classify_news_career_tier(p: sqlite3.Row) -> str:
    byr = p["born_year"]
    dyr = p["died_year"]
    if p["living"] or (dyr and dyr >= 1950) or (byr and byr >= 1910):
        return "modern"
    if (byr and byr >= 1820) or (dyr and dyr >= 1850):
        return "historical"
    return "pre_modern"


def _is_quebec_place(place: str) -> bool:
    fp = ri.fold(place)
    return any(k in fp for k in ("quebec", "montreal", "trois-rivieres", "nouvelle-france", "new france", "acadie", "bas-canada"))


def build_news_career_urls(p: sqlite3.Row) -> dict[str, str]:
    raw_p = json.loads(p["raw_json"]) if "raw_json" in p.keys() and p["raw_json"] else {}
    given, surname = split_name(p["name"], name_order=raw_p.get("name_order"))
    full = _clean_full_name(p["name"]) or f"{given} {surname}".strip()
    place = p["birthplace"] or ""
    ctry = "" if (p["birth_country"] or "") == "Other" else (p["birth_country"] or "")
    byr = p["born_year"]
    dyr = p["died_year"]
    tier = classify_news_career_tier(p)
    urls: dict[str, str] = {}
    q_exact = f'"{full}"'
    loc_short = _PLACE_SEP_RE.split(place)[0].strip() if place else ctry
    if tier == "modern":
        loc_hint = ctry or loc_short
        urls["web_career_news"] = f"https://www.google.com/search?q={quote_plus(q_exact + (' ' + loc_hint if loc_hint else ''))}"
        if not p["living"]:
            if ctry == "Canada" and _is_quebec_place(place):
                obit_kw = 'necrologie OR "avis de deces" OR obituary'
            else:
                obit_kw = _OBIT_TERMS.get(ctry, "obituary")
            urls["obituary_search"] = f"https://www.google.com/search?q={quote_plus(q_exact + ' ' + obit_kw + (f' {dyr}' if dyr else ''))}"
    elif tier == "historical":
        urls["web_historical_news"] = f"https://www.google.com/search?q={quote_plus(q_exact + (' ' + loc_short if loc_short else ''))}"
        if ctry == "USA":
            yr_from = max(1836, (byr or 1850) + 15)
            yr_to = min(1963, (dyr or (byr + 75 if byr else 1950)) + 2)
            urls["chronicling_america"] = f"https://chroniclingamerica.loc.gov/search/pages/results/?proxtext={quote_plus(full)}&date1={yr_from}&date2={yr_to}&dateFilterType=yearRange"
        elif ctry == "Australia":
            urls["trove_newspapers"] = f"https://trove.nla.gov.au/search/category/newspapers?keyword={quote_plus(q_exact)}"
        elif ctry == "New Zealand":
            urls["papers_past"] = f"https://paperspast.natlib.govt.nz/newspapers?query={quote_plus(q_exact)}"
        elif ctry == "Brazil":
            urls["hemeroteca_digital"] = "https://memoria.bn.gov.br/"
        elif ctry == "Austria":
            urls["anno_newspapers"] = f"https://anno.onb.ac.at/anno-suche#searchMode=simple&query={quote_plus(q_exact)}"
    else:
        urls["note"] = "Pre-modern ancestor: check civil/parish/notarial registers, local histories, or family papers first."
    return urls


def build_archive_urls(p: sqlite3.Row) -> dict[str, str]:
    raw_p = json.loads(p["raw_json"]) if "raw_json" in p.keys() and p["raw_json"] else {}
    given, surname = split_name(p["name"], name_order=raw_p.get("name_order"))
    full = _clean_full_name(p["name"]) or f"{given} {surname}".strip()
    byr = p["born_year"]
    dyr = p["died_year"]
    place = p["birthplace"] or ""
    country = "" if (p["birth_country"] or "") == "Other" else (p["birth_country"] or "")
    urls: dict[str, str] = {}

    # Web-search-ready query (works for any agent with web search, no archive login required).
    # Pair death year with death/obituary terms, or birth year with birth/civil-record terms.
    loc_hint = _PLACE_SEP_RE.split(place)[0].strip() if place else country
    if dyr:
        yr_hint = str(dyr)
        if country == "Canada" and _is_quebec_place(place):
            kw = 'necrologie OR "avis de deces" OR obituary'
        else:
            kw = _OBIT_TERMS.get(country, "obituary OR census OR burial")
    elif byr:
        yr_hint = str(byr)
        if country == "Canada" and _is_quebec_place(place):
            kw = 'bapteme OR naissance OR "avis de deces" OR census'
        else:
            kw = _BIRTH_CIVIL_TERMS.get(country, "birth OR census OR obituary")
    else:
        yr_hint = ""
        kw = _BIRTH_CIVIL_TERMS.get(country, "obituary OR census OR birth")
    web_q = " ".join(x for x in (f'"{full}"', loc_hint, yr_hint, kw) if x)
    urls["web_search_query"] = web_q

    q_exact = f'"{full}"'
    # Open-access regional portals (no paywall)
    if country == "Australia":
        urls["trove"] = f"https://trove.nla.gov.au/search/category/newspapers?keyword={quote_plus(q_exact)}"
    elif country == "New Zealand":
        urls["papers_past"] = f"https://paperspast.natlib.govt.nz/newspapers?query={quote_plus(q_exact)}"
    elif country == "Ireland":
        urls["irish_genealogy"] = "https://www.irishgenealogy.ie/en/"
        urls["ireland_census_1901_1911"] = f"https://www.census.nationalarchives.ie/search/results.jsp?surname={quote_plus(surname)}&firstname={quote_plus(given)}"
    elif country == "United Kingdom":
        if "scotland" in ri.fold(place):
            urls["scotlandspeople"] = "https://www.scotlandspeople.gov.uk/"
        else:
            urls["freebmd"] = "https://www.freebmd.org.uk/cgi/search.pl"
        urls["national_archives_uk"] = f"https://discovery.nationalarchives.gov.uk/results/r?_q={quote_plus(q_exact)}"
    elif country == "Canada" and _is_quebec_place(place):
        urls["banq"] = f"https://numerique.banq.qc.ca/patrimoine/archives?q={quote_plus(q_exact)}"
    elif country == "Italy":
        it_surname = surname
        m_maiden = re.search(r"\(([^)]+)\)", p["name"] or "")
        if m_maiden:
            cand = re.sub(r"^(?:n[eé]e|born)\s+", "", m_maiden.group(1).strip(), flags=re.I).strip()
            if cand and cand.lower() not in _NAME_SUFFIXES and not re.match(r"^(?:wife of|married to)\b", cand, re.I):
                it_surname = cand
        urls["antenati_name"] = f"https://antenati.cultura.gov.it/search-nominative/?cognome={quote_plus(it_surname)}&nome={quote_plus(given)}"
        if loc_hint and ri.fold(loc_hint) not in ri._COUNTRY_ALIASES:
            urls["antenati_registry"] = f"https://antenati.cultura.gov.it/search-registry/?localita={quote_plus(loc_hint)}"
    elif country == "France":
        if (dyr and dyr >= 1970) or (not dyr and (not byr or byr >= 1865)):
            urls["matchid_deces"] = f"https://deces.matchid.io/search?q={quote_plus(full)}"
    elif country == "Germany":
        urls["matricula"] = "https://data.matricula-online.eu/en/suchen/"
    elif country == "Austria":
        urls["matricula"] = "https://data.matricula-online.eu/en/suchen/"
        urls["anno_newspapers"] = f"https://anno.onb.ac.at/anno-suche#searchMode=simple&query={quote_plus(q_exact)}"
        if any(k in ri.fold(place) for k in ("galicia", "bukovina", "lwow", "lviv", "krakow")):
            urls["geneteka"] = "https://geneteka.genealodzy.pl/"
            urls["jri_poland"] = "https://www.jri-poland.org/"
            urls["jewishgen"] = "https://www.jewishgen.org/"
    elif country == "Netherlands":
        urls["openarchives"] = f"https://www.openarchieven.nl/search.php?name={quote_plus(full)}"
    elif country == "Russia":
        urls["pamyat_naroda"] = "https://pamyat-naroda.ru/heroes/"
        urls["obd_memorial"] = "https://obd-memorial.ru/html/"
        urls["openlist"] = f"https://ru.openlist.wiki/index.php?search={quote_plus(full)}"
        urls["yandex_archive"] = f"https://yandex.ru/archive/search?text={quote_plus(q_exact)}"
    elif country in ("Poland", "Ukraine", "Belarus", "Lithuania", "Hungary", "Slovakia"):
        urls["geneteka"] = "https://geneteka.genealodzy.pl/"
        urls["szukaj_w_archiwach"] = "https://www.szukajwarchiwach.gov.pl/"
        urls["jri_poland"] = "https://www.jri-poland.org/"
        urls["jewishgen"] = "https://www.jewishgen.org/"
        if country in ("Ukraine", "Belarus"):
            urls["pamyat_naroda"] = "https://pamyat-naroda.ru/heroes/"
            urls["obd_memorial"] = "https://obd-memorial.ru/html/"
            urls["openlist"] = f"https://ru.openlist.wiki/index.php?search={quote_plus(full)}"
    elif country == "Romania":
        urls["jewishgen"] = "https://www.jewishgen.org/"
    elif country == "Norway":
        urls["digitalarkivet"] = f"https://www.digitalarkivet.no/en/search/persons/advanced?fornavn={quote_plus(given)}&etternavn={quote_plus(surname)}"
    elif country == "Sweden":
        urls["riksarkivet"] = f"https://sok.riksarkivet.se/fritext?Sokord={quote_plus(q_exact)}"
    elif country == "Denmark":
        urls["arkivalieronline"] = "https://www.sa.dk/ao-soegesider/en/billedviser"
    elif country == "Finland":
        urls["hiski"] = "https://hiski.genealogia.fi/hiski?en"
    elif country == "Iceland":
        urls["manntal"] = "https://manntal.is/"
    elif country == "Greece":
        urls["gak"] = "https://www.gak.gr/"
    elif country in ("Croatia", "Slovenia"):
        urls["matricula"] = "https://data.matricula-online.eu/en/suchen/"
    elif country == "Argentina":
        urls["cemla"] = "https://cemla.com/buscador/"
    elif country == "Portugal":
        urls["tombo"] = "https://tombo.pt/"
    elif country == "Brazil":
        urls["hemeroteca_digital"] = "https://memoria.bn.gov.br/"
        urls["arquivo_nacional"] = "https://sian.an.gov.br/"
    elif country in ("India", "Pakistan", "Bangladesh", "Sri Lanka"):
        urls["fibis"] = "https://search.fibis.org/bin/aps_browse_sources.php"
    elif country in ("Singapore", "Malaysia"):
        urls["newspapersg"] = f"https://eresources.nlb.gov.sg/newspapers/search?q={quote_plus(q_exact)}"
    elif country in ("China", "Taiwan"):
        urls["nara_exclusion"] = f"https://catalog.archives.gov/search?q={quote_plus(q_exact + ' Chinese Exclusion')}"
    elif country == "Japan":
        urls["ndl_digital"] = f"https://dl.ndl.go.jp/search/searchResult?keyword={quote_plus(full)}"
        urls["jacar"] = "https://www.jacar.go.jp/"
    elif country == "Israel":
        urls["yad_vashem"] = "https://collections.yadvashem.org/en/names"
        urls["nli_jpress"] = f"https://www.nli.org.il/en/newspapers/?a=q&hs=1&r=1&results=1&txq={quote_plus(full)}"
        urls["jewishgen"] = "https://www.jewishgen.org/"

    # Find a Grave (global memorial index, open web)
    if not p["living"] and (not dyr or dyr >= 1850):
        fg_q = f"firstname={quote_plus(given)}&lastname={quote_plus(surname)}"
        if byr:
            fg_q += f"&birthyear={byr}&birthyearfilter=3"
        urls["findagrave"] = f"https://www.findagrave.com/memorial/search?{fg_q}"

    # FamilySearch Records (free account required for full images)
    fs_params = []
    if given:
        fs_params.append(f"q.givenName={quote_plus(given)}")
    if surname:
        fs_params.append(f"q.surname={quote_plus(surname)}")
    if byr:
        fs_params.append(f"q.birthLikeDate.from={byr - 2}&q.birthLikeDate.to={byr + 2}")
    if place:
        fs_params.append(f"q.birthLikePlace={quote_plus(place)}")
    urls["familysearch_records"] = "https://www.familysearch.org/search/record/results?" + "&".join(fs_params)

    return urls


_CATALOG_CACHE: dict[str, Any] | None = None
_COUNTRY_TO_CATALOG = {
    "USA": "United States",
    "US": "United States",
    "UK": "United Kingdom",
    "England": "United Kingdom",
    "Scotland": "United Kingdom",
    "Wales": "United Kingdom",
    "Czech Republic": "Czechia",
}
_DEFAULT_ARCHIVE_CHANNELS = [
    {"id": "civil_vital", "label": "Civil & vital registration (national, state/provincial, municipal, FOIA/Reclaim indexes)"},
    {"id": "religious_parish", "label": "Religious & parish archives (Catholic diocesan, Protestant/Reformed, Moravian, Jewish, Orthodox/Eastern)"},
    {"id": "property_probate_court", "label": "Property, probate & court records (deeds, ACRIS/open-data, wills, land patents, dockets)"},
    {"id": "newspapers_directories", "label": "Historic newspapers & directories (state/local press, non-English immigrant press, city/phone books)"},
    {"id": "military_immigration", "label": "Military, migration & consular (draft/conscription, departure/arrival manifests, naturalizations, passports)"},
    {"id": "cemetery_memorial", "label": "Cemetery & memorial archives (plot registers, burial societies, portrait/memorial cards)"},
    {"id": "local_volunteer_academic", "label": "Local finding aids & volunteer indexes (FamilySearch Wiki, GenWeb, Linkpendium, regional societies, university collections)"},
    {"id": "diaspora_community", "label": "Diaspora & community archives (migration-corridor indexes, hometown associations, ethnic societies)"},
]
_BASELINE_NOTICE = (
    "MINIMUM BASELINE FLOOR ONLY — NOT EXHAUSTIVE. Always run locality, denomination, and local-language "
    "archive discovery (`research.py discover <id-or-place>`) before marking any branch exhausted, and scope "
    "ledger negatives to a specific collection/volume/year range."
)


def _load_archive_catalog() -> dict[str, Any]:
    global _CATALOG_CACHE
    if _CATALOG_CACHE is None:
        cp = pathlib.Path(__file__).resolve().parent / "archive_catalog.json"
        if cp.is_file():
            _CATALOG_CACHE = json.loads(cp.read_text(encoding="utf-8"))
        else:
            _CATALOG_CACHE = {"channels": _DEFAULT_ARCHIVE_CHANNELS, "countries": {}, "regional_and_community": {}, "general_finding_aids": []}
    return _CATALOG_CACHE


def _load_ledger_dict() -> dict[str, Any]:
    lp = ROOT / "research_ledger.json"
    if lp.is_file():
        try:
            d = json.loads(lp.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


_COUNTRY_TO_REGIONAL_GROUPS: dict[str, tuple[str, ...]] = {
    "Lebanon": ("Middle East, North Africa and Persian Gulf", "Christian missions and church manuscripts"),
    "Syria": ("Middle East, North Africa and Persian Gulf", "Christian missions and church manuscripts"),
    "Palestine": ("Middle East, North Africa and Persian Gulf", "Jewish communities and diaspora"),
    "Israel": ("Jewish communities and diaspora", "Middle East, North Africa and Persian Gulf"),
    "Egypt": ("Middle East, North Africa and Persian Gulf",),
    "Iraq": ("Middle East, North Africa and Persian Gulf",),
    "Turkey": ("Middle East, North Africa and Persian Gulf", "Christian missions and church manuscripts"),
    "Poland": ("Galicia and Bukovina (Poland, Ukraine and Romania)", "Central and Eastern Europe, including the former Habsburg lands", "Jewish communities and diaspora"),
    "Ukraine": ("Galicia and Bukovina (Poland, Ukraine and Romania)", "Caucasus, Russian Empire and Soviet repression", "Jewish communities and diaspora"),
    "Romania": ("Galicia and Bukovina (Poland, Ukraine and Romania)", "Central and Eastern Europe, including the former Habsburg lands"),
    "Austria": ("Central and Eastern Europe, including the former Habsburg lands", "Europe and European parish registers"),
    "Hungary": ("Central and Eastern Europe, including the former Habsburg lands",),
    "Czechia": ("Central and Eastern Europe, including the former Habsburg lands",),
    "Slovakia": ("Central and Eastern Europe, including the former Habsburg lands",),
    "Belarus": ("Caucasus, Russian Empire and Soviet repression", "Jewish communities and diaspora"),
    "Russia": ("Caucasus, Russian Empire and Soviet repression",),
    "Moldova": ("Caucasus, Russian Empire and Soviet repression", "Jewish communities and diaspora"),
    "Georgia": ("Caucasus, Russian Empire and Soviet repression",),
    "Armenia": ("Caucasus, Russian Empire and Soviet repression",),
    "Azerbaijan": ("Caucasus, Russian Empire and Soviet repression",),
    "India": ("British Empire and Commonwealth",),
    "Pakistan": ("British Empire and Commonwealth",),
    "Bangladesh": ("British Empire and Commonwealth",),
    "Sri Lanka": ("British Empire and Commonwealth",),
    "Jamaica": ("British Empire and Commonwealth", "Slavery, slave trade and emancipation"),
    "Barbados": ("British Empire and Commonwealth", "Slavery, slave trade and emancipation"),
    "Trinidad and Tobago": ("British Empire and Commonwealth", "Slavery, slave trade and emancipation"),
    "United Kingdom": ("British Empire and Commonwealth", "Europe and European parish registers"),
    "Canada": ("British Empire and Commonwealth",),
    "Australia": ("British Empire and Commonwealth",),
    "New Zealand": ("British Empire and Commonwealth",),
    "Norway": ("Nordic migration",),
    "Sweden": ("Nordic migration",),
    "Denmark": ("Nordic migration",),
    "Finland": ("Nordic migration",),
}


def _match_baseline_archives(country: str, place: str = "", ledger: dict[str, Any] | None = None, limit: int = 10) -> list[dict[str, str]]:
    cat = _load_archive_catalog()
    ck = _COUNTRY_TO_CATALOG.get(country, country)
    place_f = ri.fold(place)
    tokens = [t.strip() for t in re.split(r"[,;/()]+", place_f) if len(t.strip()) >= 2]
    out: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    # 1. Previously discovered repo-local archives first (compounding discovery)
    if ledger:
        for da in ledger.get("discovered_archives") or ():
            if not isinstance(da, dict):
                continue
            reg_f = ri.fold(f"{da.get('region', '')} {da.get('archive', '')} {da.get('notes', '')}")
            if (ck and ri.fold(ck) in reg_f) or (country and ri.fold(country) in reg_f) or any(t in reg_f for t in tokens if len(t) >= 3):
                u = (da.get("url") or "").strip()
                if u and u in seen_urls:
                    continue
                if u:
                    seen_urls.add(u)
                out.append({
                    "source": da.get("archive", ""),
                    "url": u,
                    "notes": da.get("notes", ""),
                    "origin": "discovered_archives",
                })

    # 2. Curated baseline floor entries for country (prioritizing entries matching local tokens)
    c_items = list((cat.get("countries") or {}).get(ck, ()))
    if tokens:
        c_items.sort(
            key=lambda e: (
                0 if any(t in ri.fold(f"{e.get('source', '')} {e.get('notes', '')}") for t in tokens if len(t) >= 3) else 1,
                e.get("source", ""),
            )
        )
    for e in c_items:
        u = (e.get("url") or "").strip()
        if u and u in seen_urls:
            continue
        if u:
            seen_urls.add(u)
        out.append({"source": e.get("source", ""), "url": u, "notes": e.get("notes", ""), "origin": "baseline_catalog"})
        if len(out) >= limit:
            break

    # 3. Matching regional_and_community groups (covers historical empires, diaspora, and territories without standalone country keys)
    if len(out) < limit:
        reg_groups = list(_COUNTRY_TO_REGIONAL_GROUPS.get(ck, ()))
        if any(k in place_f for k in ("galicia", "bukovina", "habsburg", "bohemia", "moravia")):
            reg_groups.append("Galicia and Bukovina (Poland, Ukraine and Romania)")
        if any(k in place_f for k in ("jewish", "yiddish", "shtetl", "pale of settlement")):
            reg_groups.append("Jewish communities and diaspora")
        reg_map = cat.get("regional_and_community") or {}
        for gname in dict.fromkeys(reg_groups):
            for e in reg_map.get(gname, ()):
                u = (e.get("url") or "").strip()
                if u and u in seen_urls:
                    continue
                if u:
                    seen_urls.add(u)
                out.append({
                    "source": e.get("source", ""),
                    "url": u,
                    "notes": e.get("notes", ""),
                    "origin": f"regional:{gname}",
                })
                if len(out) >= limit:
                    break
            if len(out) >= limit:
                break
    return out


def _build_discovery_queries(place: str, country: str, era: str = "", religion: str = "") -> list[dict[str, str]]:
    """Build archive-discovery meta-search queries (finding archives, not just person names)."""
    loc = place.strip() or country.strip() or "target locality"
    parts = [p.strip() for p in loc.split(",") if p.strip()]
    locality = parts[0] if parts else loc
    region = parts[1] if len(parts) >= 2 else (country or "")
    era_hint = f" {era}" if era else ""
    queries = [
        {
            "channel": "local_volunteer_academic",
            "purpose": "FamilySearch Wiki & regional finding aids",
            "query": f'site:familysearch.org/en/wiki "{locality}" {region} genealogy records'.strip(),
        },
        {
            "channel": "religious_parish",
            "purpose": "Parish, diocesan, or denominational archives (registers, memoirs, diocesan inventories)",
            "query": f'"{locality}" {region} {religion or "church OR parish OR diocese"} registers archives digitized{era_hint}'.strip(),
        },
        {
            "channel": "civil_vital",
            "purpose": "Regional/municipal civil indexes, FOIA/Reclaim datasets, volunteer transcriptions",
            "query": f'"{locality}" {region} genealogy index civil vital records database'.strip(),
        },
        {
            "channel": "property_probate_court",
            "purpose": "Deeds, open-data property portals, probate, wills & court indexes",
            "query": f'"{locality}" {region} deeds OR probate OR wills OR "open data" historical index'.strip(),
        },
        {
            "channel": "newspapers_directories",
            "purpose": "State/local digitized newspapers, non-English immigrant press & city directories",
            "query": f'"{locality}" {region} historic newspapers OR "city directory" digitized archive'.strip(),
        },
        {
            "channel": "cemetery_memorial",
            "purpose": "Cemetery plot registers, burial societies & portrait/memorial archives",
            "query": f'"{locality}" {region} cemetery burial register OR memorial archive'.strip(),
        },
        {
            "channel": "military_immigration",
            "purpose": "Conscription/draft rolls, departure/arrival manifests, naturalizations & consular posts",
            "query": f'"{locality}" {region} naturalization OR conscription OR passenger list archive{era_hint}'.strip(),
        },
        {
            "channel": "diaspora_community",
            "purpose": "Community/diaspora indexes, hometown societies & university digital collections",
            "query": f'"{locality}" {region} genealogy society OR diaspora archive OR digital collection'.strip(),
        },
    ]
    cf = ri.fold(country)
    if cf in ("venezuela", "spain", "mexico", "argentina", "colombia"):
        queries.append({
            "channel": "local_volunteer_academic",
            "purpose": "Spanish-language regional index & archive discovery",
            "query": f'"{locality}" {region} archivo parroquial OR "registro civil" OR indice genealogico'.strip(),
        })
    elif cf == "italy":
        queries.append({
            "channel": "religious_parish",
            "purpose": "Italian diocesan/parish inventory & provincial archive discovery",
            "query": f'"{locality}" archivio diocesano OR "registri parrocchiali" OR "liste di leva" OR SIUSA'.strip(),
        })
    elif cf in ("germany", "austria", "switzerland"):
        queries.append({
            "channel": "religious_parish",
            "purpose": "German-language parish, Ortsfamilienbuch & cantonal/state archive discovery",
            "query": f'"{locality}" Kirchenbuch OR Ortsfamilienbuch OR Staatsarchiv OR Adressbuch'.strip(),
        })
    elif cf in ("china", "taiwan", "japan", "south korea", "north korea"):
        queries.append({
            "channel": "local_volunteer_academic",
            "purpose": "CJK genealogy, clan zupu/jokbo/koseki & local gazetteer archive discovery",
            "query": f'"{locality}" 族譜 OR 家譜 OR 戸籍 OR 地方志 OR 檔案館'.strip(),
        })
    elif cf in ("lebanon", "syria", "palestine", "egypt", "iraq", "jordan", "morocco"):
        queries.append({
            "channel": "religious_parish",
            "purpose": "Arabic/Levantine church, consular & Ottoman population register discovery",
            "query": f'"{locality}" سجل نفوس OR أرشيف كنيسة OR الهجرة المهجر OR Ottoman Nufus'.strip(),
        })
    elif cf in ("poland", "ukraine", "belarus", "russia", "moldova"):
        queries.append({
            "channel": "religious_parish",
            "purpose": "Slavic/Eastern European metrical book & state archive discovery",
            "query": f'"{locality}" метрическая книга OR метричні книги OR księgi metrykalne OR архив'.strip(),
        })
    elif cf == "france":
        queries.append({
            "channel": "civil_vital",
            "purpose": "French departmental archives (état civil & registres paroissiaux)",
            "query": f'"{locality}" "archives départementales" "état civil" OR "registres paroissiaux"'.strip(),
        })
    elif cf in ("brazil", "portugal"):
        queries.append({
            "channel": "religious_parish",
            "purpose": "Portuguese-language parish, cartório & immigration archive discovery",
            "query": f'"{locality}" "arquivo distrital" OR "registro civil" OR paroquiais OR "cartório"'.strip(),
        })
    return queries


def cmd_discover(args: argparse.Namespace) -> None:
    """Layer 1+2 archive discovery: baseline floor + discovered_archives + 8-channel meta-queries."""
    con, _, _ = ri.ensure_index()
    ledger = _load_ledger_dict()
    cat = _load_archive_catalog()
    channels = cat.get("channels") or _DEFAULT_ARCHIVE_CHANNELS

    target_label = args.target
    place = args.target
    country = args.country or ""
    era = ""
    person_id = None

    row = con.execute("SELECT * FROM people WHERE id = ?", (args.target,)).fetchone()
    if not row:
        row = con.execute(
            "SELECT * FROM people WHERE name_fold LIKE ? ORDER BY is_direct DESC, gen ASC LIMIT 1",
            (f"%{ri.fold(args.target)}%",),
        ).fetchone()
    if row:
        person_id = row["id"]
        target_label = f"{row['name']} [{row['id']}]"
        place = row["birthplace"] or row["buried"] or args.target
        if not country:
            country = row["birth_country"] or ri.infer_country(place) or ""
        byr = row["born_year"] or ri.extract_year(row["born"])
        dyr = row["died_year"] or ri.extract_year(row["died"])
        if byr and dyr:
            era = f"{byr}-{dyr}"
        elif byr:
            era = str(byr)
        elif dyr:
            era = str(dyr)
    elif not country:
        country = ri.infer_country(place) or ""

    baseline = _match_baseline_archives(country, place, ledger=ledger, limit=args.limit)
    queries = _build_discovery_queries(place, country, era=era, religion=args.religion or "")

    # Check which channels already appear in ledger negatives for this locality/person
    checked_channels: set[str] = set()
    kw_blob = ri.fold(f"{target_label} {place}").split()
    key_tokens = [t for t in kw_blob if len(t) >= 2][:8]
    for sec in ("negative_archives", "exhausted_searches"):
        for item in ledger.get(sec) or ():
            if not isinstance(item, dict):
                continue
            ib = ri.fold(json.dumps(item))
            if any(t in ib for t in key_tokens):
                ch = item.get("channel")
                if ch:
                    checked_channels.add(ch)

    unexplored = [c["id"] for c in channels if c["id"] not in checked_channels]
    payload = {
        "target": target_label,
        "person_id": person_id,
        "place": place,
        "country": country,
        "era": era,
        "baseline_notice": _BASELINE_NOTICE,
        "baseline_archives": baseline,
        "channels": channels,
        "unexplored_channels": unexplored,
        "discovery_queries": queries,
        "general_finding_aids": (cat.get("general_finding_aids") or [])[:6],
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print(f"=== ARCHIVE DISCOVERY: {target_label} ===")
    print(f"Place: {place or '?'} | Country: {country or '?'}" + (f" | Era: {era}" if era else ""))
    print(f"NOTE: {_BASELINE_NOTICE}")

    print(f"\n--- Baseline Floor & Previously Discovered Archives ({len(baseline)}) ---")
    if baseline:
        for b in baseline:
            tag = "DISCOVERED" if b["origin"] == "discovered_archives" else "BASELINE"
            print(f"  [{tag}] {b['source']} — {b['url']}")
            if b.get("notes"):
                print(f"      {b['notes']}")
    else:
        print("  (no baseline entries matched; rely on the meta-search discovery queries below)")

    print(f"\n--- Archive Discovery Meta-Queries (8 Channels; {len(unexplored)} unexplored in ledger) ---")
    for q in queries:
        print(f"  [{q['channel']}] {q['purpose']}:")
        print(f"      {q['query']}")

    print("\n--- After Discovery ---")
    print("  1. Save newly found regional archives via `add_ledger.discovered_archives` in `research.py apply`.")
    print("  2. Scope any negative ledger entry to the exact collection/volume/year range + `unexplored_channels`.")


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_index(args: argparse.Namespace) -> None:
    con, rebuilt, dt = ri.ensure_index(force=args.rebuild)
    status = "Rebuilt" if rebuilt else "Up to date"
    print(f"{status} {ri.DB_PATH.name} in {dt * 1000:.2f} ms ({ri.DB_PATH.stat().st_size // 1024} KB)")
    for tbl in ("people", "relations", "sources", "maternal_profiles", "ancestry_profiles", "local_files", "ledger_ruled_out", "ledger_archives", "ledger_checked_news_careers", "log_lines", "fts_all"):
        cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"  {tbl:18s}: {cnt}")


def cmd_check_log(args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    terms = expand_terms(args.query, con=con)
    fq = ri.fts_query_for_terms(terms)
    if len(terms) > 1:
        print(f"Spelling variants expanded: {', '.join(terms)}")

    # Single FTS5 pass across ruled_out, negative_archive, and log_line
    ruled_ids: list[int] = []
    arch_ids: list[int] = []
    log_hits: list[sqlite3.Row] = []
    log_cap = args.limit * 3
    for row in con.execute(
        "SELECT entity_type, entity_id, title, body, extra FROM fts_all "
        "WHERE entity_type IN ('ruled_out', 'negative_archive', 'log_line') AND fts_all MATCH ? "
        "ORDER BY bm25(fts_all)",
        (fq,),
    ):
        et = row["entity_type"]
        if et == "ruled_out":
            ruled_ids.append(int(row["entity_id"]))
        elif et == "negative_archive":
            arch_ids.append(int(row["entity_id"]))
        elif len(log_hits) < log_cap:
            log_hits.append(row)

    print(f"\n=== RULED-OUT LOOKALIKES ({len(ruled_ids)}) ===")
    if ruled_ids:
        ph = ",".join("?" * len(ruled_ids))
        for r in con.execute(f"SELECT * FROM ledger_ruled_out WHERE id IN ({ph})", ruled_ids).fetchall():
            print(f"  [RULED OUT | {r['branch']}] {r['name']}")
            print(f"    -> {r['reason']}")
    else:
        print("  (none in research_ledger.json)")

    print(f"\n=== NEGATIVE ARCHIVES & CATALOG GAPS ({len(arch_ids)}) ===")
    if arch_ids:
        ph = ",".join("?" * len(arch_ids))
        for n in con.execute(f"SELECT * FROM ledger_archives WHERE id IN ({ph})", arch_ids).fetchall():
            print(f"  [{n['status'].upper()} | {n['branch']}] {n['archive']}")
            print(f"    Target: {n['target']}")
            print(f"    Gap/Next: {n['gap_or_next']}")
    else:
        print("  (none in research_ledger.json)")

    by_file: dict[str, list[sqlite3.Row]] = {}
    for row in log_hits:
        by_file.setdefault(row["extra"], []).append(row)
    for fname in ("SEARCH_LOG.md", "OPEN_QUESTIONS.md", *ri._EXTRA_MD):
        rows = by_file.get(fname, [])
        print(f"\n=== {fname} ({len(rows)} top FTS matches) ===")
        for r in rows[: args.limit]:
            lno = r["entity_id"].split(":")[-1]
            snippet = r["body"] if len(r["body"]) <= 180 else r["body"][:177] + "..."
            print(f"  L{lno} ({r['title'][:55]}): {snippet}")


def cmd_search(args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    terms = [ri.fold(args.query).strip()] if args.exact else expand_terms(args.query, con=con)
    fq = ri.fts_query_for_terms(terms)

    if args.type:
        rows = list(con.execute(
            "SELECT entity_id, title, body, extra FROM fts_all WHERE entity_type=? AND fts_all MATCH ? ORDER BY bm25(fts_all) LIMIT ?",
            (args.type, fq, args.limit),
        ).fetchall())
        if _CJK_RE.search(args.query):
            seen_ids = {r["entity_id"] for r in rows}
            like_q = f"%{args.query}%"
            for r in con.execute(
                "SELECT entity_id, title, body, extra FROM fts_all WHERE entity_type=? AND (title LIKE ? OR body LIKE ?) LIMIT ?",
                (args.type, like_q, like_q, args.limit),
            ).fetchall():
                if r["entity_id"] not in seen_ids and len(rows) < args.limit:
                    seen_ids.add(r["entity_id"])
                    rows.append(r)
        out: dict[str, list[dict]] = {args.type: [dict(r) for r in rows]}
    else:
        types = ("ruled_out", "negative_archive", "person", "source", "maternal", "ancestry", "local_file", "log_line")
        out = {t: [] for t in types}
        lim = args.limit
        full_buckets = 0
        total_buckets = len(types)
        fts_rows = list(con.execute(
            "SELECT entity_type, entity_id, title, body, extra FROM fts_all WHERE fts_all MATCH ? ORDER BY bm25(fts_all)",
            (fq,),
        ).fetchall())
        if _CJK_RE.search(args.query):
            seen_keys = {(r["entity_type"], r["entity_id"]) for r in fts_rows}
            like_q = f"%{args.query}%"
            for r in con.execute(
                "SELECT entity_type, entity_id, title, body, extra FROM fts_all WHERE title LIKE ? OR body LIKE ?",
                (like_q, like_q),
            ).fetchall():
                key = (r["entity_type"], r["entity_id"])
                if key not in seen_keys:
                    seen_keys.add(key)
                    fts_rows.append(r)
        for r in fts_rows:
            et = r["entity_type"]
            bucket = out.get(et)
            if bucket is not None and len(bucket) < lim:
                bucket.append({"entity_id": r["entity_id"], "title": r["title"], "body": r["body"], "extra": r["extra"]})
                if len(bucket) == lim:
                    full_buckets += 1
                    if full_buckets == total_buckets:
                        break

    if args.json:
        print(json.dumps({"query": args.query, "terms": terms, "results": out}, ensure_ascii=False, indent=2))
        return

    if len(terms) > 1:
        print(f"Query variants: {', '.join(terms)}")

    if out.get("ruled_out"):
        print(f"\n[!] RULED-OUT ALERTS ({len(out['ruled_out'])}):")
        for r in out["ruled_out"]:
            print(f"  - [{r['extra']}] {r['title']} :: {r['body'][:140]}")

    if out.get("negative_archive"):
        print(f"\n[!] NEGATIVE ARCHIVES / GAPS ({len(out['negative_archive'])}):")
        for r in out["negative_archive"]:
            print(f"  - [{r['extra'].upper()}] {r['title']} :: {r['body'][:140]}")

    labels = [
        ("person", "people.json"),
        ("source", "sources.json"),
        ("maternal", "maternal_ancestors.json"),
        ("ancestry", "ancestry_trees_full.json"),
        ("local_file", "Local archives (documents/ & ancestry/media/)"),
        ("log_line", "Logs (SEARCH_LOG / OPEN_QUESTIONS)"),
    ]
    for etype, label in labels:
        if etype not in out:
            continue
        rows = out[etype]
        print(f"\n=== {label} ({len(rows)} shown) ===")
        for r in rows:
            snippet = r["body"] if len(r["body"]) <= 125 else r["body"][:122] + "..."
            print(f"  [{r['entity_id']}] ({r['extra']}) {r['title'][:70]} | {snippet}")


def cmd_person(args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    q = args.target
    row = con.execute("SELECT * FROM people WHERE id = ?", (q,)).fetchone()
    if not row:
        fq = ri.fts_query_for_terms([ri.fold(q)])
        hits = list(con.execute(
            "SELECT entity_id FROM fts_all WHERE entity_type='person' AND fts_all MATCH ? ORDER BY bm25(fts_all) LIMIT 10",
            (fq,),
        ).fetchall())
        if _CJK_RE.search(q):
            seen_h = {h[0] for h in hits}
            like_q = f"%{q}%"
            for h in con.execute(
                "SELECT entity_id FROM fts_all WHERE entity_type='person' AND (title LIKE ? OR body LIKE ?) LIMIT 10",
                (like_q, like_q),
            ).fetchall():
                if h[0] not in seen_h and len(hits) < 10:
                    seen_h.add(h[0])
                    hits.append(h)
        if not hits:
            sys.exit(f"No person matching {q!r} in people.json.")
        if len(hits) > 1:
            print(f"Multiple matches for {q!r} (showing top match; pass exact ID for another):")
            ph = ",".join("?" * len(hits))
            ids = [h[0] for h in hits]
            for m in con.execute(f"SELECT id, gen, name, born, died, lineage FROM people WHERE id IN ({ph})", ids).fetchall():
                print(f"  [{m['id']}] Gen {m['gen']} ({m['lineage']}) — {m['name']} ({m['born']} – {m['died']})")
            print()
        row = con.execute("SELECT * FROM people WHERE id = ?", (hits[0][0],)).fetchone()

    p = json.loads(row["raw_json"])
    pid = p["id"]
    print(f"=== {p['name']} [{pid}] (Gen {row['gen']} | lineage: {row['lineage']} | direct: {'YES' if row['is_direct'] else 'no'}) ===")
    for k in ("born", "birthplace", "died", "buried", "living", "under13"):
        if p.get(k) not in (None, ""):
            print(f"  {k}: {p[k]}")
    if p.get("tags"):
        print(f"  tags: {', '.join(p['tags'])}")
    if p.get("attributes"):
        print("  attributes:")
        for ak, av in p["attributes"].items():
            print(f"    - {ak}: {av}")
    if p.get("native_name"):
        raw_nn = p["native_name"]
        print(f"  native name: {raw_nn.get('text') if isinstance(raw_nn, dict) else raw_nn}")
    for tag in p.get("lineage_tags") or []:
        print(f"  {tag.get('label')}: {tag.get('value')}")
    if p.get("other_names"):
        print("  Also recorded as:")
        for on in p["other_names"]:
            print(f"    - {on.get('name')} ({on.get('where', '')})")
    if p.get("careers"):
        print(f"\n  Careers ({len(p['careers'])}):")
        for c in p["careers"]:
            meta = " · ".join(filter(None, [c.get("org"), c.get("years"), c.get("place")]))
            print(f"    - {c.get('role')}" + (f" ({meta})" if meta else "") + (f" — {c.get('summary')}" if c.get("summary") else ""))
    if p.get("news"):
        print(f"\n  In the News ({len(p['news'])}):")
        for nw in p["news"]:
            meta = " · ".join(filter(None, [nw.get("publication"), nw.get("date")]))
            print(f"    - {nw.get('title')}" + (f" ({meta})" if meta else ""))
            if nw.get("url"):
                print(f"        {nw['url']}")

    rels_by_type: dict[str, list[sqlite3.Row]] = {"parent": [], "spouse": [], "sibling": []}
    for r in con.execute(
        "SELECT r.rel_type, r.dst_id, r.status, r.divorced, p.name, p.gen FROM relations r LEFT JOIN people p ON p.id=r.dst_id WHERE r.src_id=?",
        (pid,),
    ).fetchall():
        bucket = rels_by_type.get(r["rel_type"])
        if bucket is not None:
            bucket.append(r)

    for rtype, heading in (("parent", "Parents"), ("spouse", "Spouses"), ("sibling", "Siblings")):
        rels = rels_by_type[rtype]
        if rels or rtype == "parent":
            print(f"\n  {heading} ({len(rels)}):")
            for r in rels:
                div = " (divorced)" if r["divorced"] else ""
                print(f"    - [{r['dst_id']}] {r['name'] or '?'}{div} [{r['status']}]")

    children = con.execute(
        "SELECT r.src_id, r.status, p.name, p.gen FROM relations r JOIN people p ON p.id=r.src_id WHERE r.dst_id=? AND r.rel_type='parent' ORDER BY p.born_year",
        (pid,),
    ).fetchall()
    if children:
        print(f"\n  Children ({len(children)}):")
        for ch in children:
            print(f"    - [{ch['src_id']}] {ch['name']} (Gen {ch['gen']}) [{ch['status']}]")

    notes = list(p.get("notes", [])) + [n for n in p.get("public_notes", []) if n not in p.get("notes", [])]
    if notes:
        print(f"\n  Notes ({len(notes)}):")
        for n in notes:
            print(f"    - {n}")

    srcs = con.execute(
        "SELECT s.id, s.title, s.url, s.is_local FROM person_sources ps JOIN sources s ON s.id=ps.source_id WHERE ps.person_id=?",
        (pid,),
    ).fetchall()
    print(f"\n  Sources ({len(srcs)}):")
    for s in srcs:
        tag = "LOCAL" if s["is_local"] else ("EXT" if s["url"] else "NO-URL")
        print(f"    - [{s['id']}] ({tag}) {s['title']}")
        if s["url"]:
            print(f"        {s['url']}")

    # Surface any unlinked local files that mention this person's surname+given name
    given, surname = split_name(p["name"], name_order=p.get("name_order"))
    if given and surname:
        lf_q = ri.fts_query_for_terms([f"{given} {surname}"])
        unlinked = con.execute(
            "SELECT l.path, l.title_hint FROM fts_all f JOIN local_files l ON l.path=f.entity_id "
            "WHERE f.entity_type='local_file' AND l.is_referenced=0 AND f.fts_all MATCH ? LIMIT 5",
            (lf_q,),
        ).fetchall()
        if unlinked:
            print(f"\n  [!] Unlinked local scans matching {given} {surname} ({len(unlinked)}):")
            for u in unlinked:
                print(f"    - {u['path']} ({u['title_hint']})")


def cmd_sql(args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    q = args.query.strip()
    if not _SQL_READONLY_RE.match(q):
        sys.exit("Refused: `research.py sql` is read-only (SELECT / WITH / PRAGMA / EXPLAIN only).")
    t0 = time.perf_counter()
    rows = con.execute(q).fetchall()
    dt = (time.perf_counter() - t0) * 1000
    dicts = [dict(r) for r in rows[: args.limit]]
    if args.json:
        print(json.dumps({"elapsed_ms": round(dt, 3), "total_rows": len(rows), "rows": dicts}, ensure_ascii=False, indent=2))
        return
    if not dicts:
        print(f"(0 rows, {dt:.2f} ms)")
        return
    cols = list(dicts[0].keys())
    widths = {c: min(48, max(len(c), max(len(str(d[c] or "")) for d in dicts))) for c in cols}
    print(" | ".join(c.ljust(widths[c]) for c in cols))
    print("-+-".join("-" * widths[c] for c in cols))
    for d in dicts:
        print(" | ".join(str(d[c] or "")[: widths[c]].ljust(widths[c]) for c in cols))
    if len(rows) > args.limit:
        print(f"... +{len(rows) - args.limit} more rows (use --limit)")
    print(f"({len(rows)} rows in {dt:.2f} ms)")


def cmd_stats(_args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    # Single-pass aggregation across `people` (replaces 14 separate table scans)
    agg = con.execute(
        """
        SELECT
            COUNT(*) AS tot,
            COALESCE(SUM(is_direct), 0) AS direct,
            COALESCE(SUM(living), 0) AS living,
            COALESCE(SUM(under13), 0) AS u13,
            COALESCE(SUM(CASE WHEN is_direct=1 AND born='' THEN 1 ELSE 0 END), 0) AS g_born,
            COALESCE(SUM(CASE WHEN is_direct=1 AND birthplace='' THEN 1 ELSE 0 END), 0) AS g_bp,
            COALESCE(SUM(CASE WHEN is_direct=1 AND living=0 AND died='' THEN 1 ELSE 0 END), 0) AS g_died,
            COALESCE(SUM(CASE WHEN is_direct=1 AND living=0 AND buried='' THEN 1 ELSE 0 END), 0) AS g_bur,
            COALESCE(SUM(CASE WHEN is_direct=1 AND parent_count=0 THEN 1 ELSE 0 END), 0) AS g_par,
            COALESCE(SUM(CASE WHEN is_direct=1 AND probable_parents>0 THEN 1 ELSE 0 END), 0) AS g_prob,
            COALESCE(SUM(CASE WHEN is_direct=1 AND local_source_count=0 THEN 1 ELSE 0 END), 0) AS g_loc,
            COALESCE(SUM(CASE WHEN is_child=0 THEN 1 ELSE 0 END), 0) AS eligible,
            COALESCE(SUM(CASE WHEN is_child=0 AND career_count>0 THEN 1 ELSE 0 END), 0) AS has_car,
            COALESCE(SUM(CASE WHEN is_child=0 AND news_count>0 THEN 1 ELSE 0 END), 0) AS has_nw
        FROM people
        """
    ).fetchone()
    tot, direct, living, u13 = agg["tot"], agg["direct"], agg["living"], agg["u13"]
    print(f"=== TREE OVERVIEW: {tot} people ({direct} direct ancestors, {living} living, {u13} under13) ===")

    print("\nBy lineage:")
    for r in con.execute("SELECT lineage, COUNT(*) c, SUM(is_direct) d, SUM(probable_parents>0) p FROM people GROUP BY lineage ORDER BY c DESC"):
        print(f"  {r['lineage']:10s}: {r['c']:3d} total | {r['d']:3d} direct | {r['p']:2d} w/ probable parents")

    print("\nBy birth country:")
    for r in con.execute("SELECT COALESCE(NULLIF(birth_country,''), '(unknown)') ctry, COUNT(*) c, SUM(is_direct) d FROM people GROUP BY ctry ORDER BY c DESC"):
        print(f"  {r['ctry']:12s}: {r['c']:3d} total | {r['d']:3d} direct")

    print("\nDirect-ancestor data gaps (high-ROI research targets):")
    gaps = [
        ("Missing born date", agg["g_born"]),
        ("Missing birthplace", agg["g_bp"]),
        ("Missing died date (deceased)", agg["g_died"]),
        ("Missing buried place (deceased)", agg["g_bur"]),
        ("Zero parents (brick wall)", agg["g_par"]),
        ("Probable parent links", agg["g_prob"]),
        ("Zero local archived scans", agg["g_loc"]),
    ]
    for label, cnt in gaps:
        print(f"  {label:32s}: {cnt:3d} / {direct}")

    print("\nTop external-only source domains (candidates for local archiving):")
    for r in con.execute("SELECT domain, COUNT(*) c FROM sources WHERE is_local=0 AND domain!='' GROUP BY domain ORDER BY c DESC LIMIT 10"):
        print(f"  {r['domain']:35s}: {r['c']:3d}")

    lf_counts = dict(
        con.execute("SELECT bucket, COUNT(*) FROM local_files WHERE is_referenced=0 GROUP BY bucket").fetchall()
    )
    unref_anc = lf_counts.get("ancestry_media", 0)
    unref_doc = lf_counts.get("documents", 0)
    mat_new = con.execute("SELECT COUNT(*) FROM maternal_profiles WHERE in_people_json=0 AND gen IS NOT NULL").fetchone()[0]
    print(f"\nCareers & News coverage (excluding under13/is_child): {agg['has_car']}/{agg['eligible']} with structured careers, {agg['has_nw']}/{agg['eligible']} with news articles")
    mig_sum = _mig().summarize_migrations(ROOT)
    print(
        f"Migrations: {mig_sum['total_migrations']} recorded across {mig_sum['people_with_migrations']} people "
        f"({mig_sum['confirmed']} confirmed, {mig_sum['probable']} probable, {mig_sum['inferred']} inferred) | "
        f"{mig_sum['gaps_total']} uncovered gap(s) ({mig_sum['gaps_generational']} generational, {mig_sum['gaps_intra_life']} intra-life)"
    )
    print(f"Local unlinked assets: {unref_anc} ancestry/media files, {unref_doc} documents/ files, {mat_new} maternal snapshot profiles not yet in people.json")


def _git_status_summary(root: pathlib.Path) -> dict[str, Any] | None:
    """Return active git branch and dirty file count for root, or None if not in a git repo."""
    try:
        br = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if br.returncode != 0:
            return None
        st = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if st.returncode != 0:
            return None
        dirty = sum(1 for ln in st.stdout.splitlines() if ln.strip())
        return {"branch": br.stdout.strip(), "dirty_files": dirty}
    except (OSError, subprocess.SubprocessError):
        return None


def cmd_handoff(args: argparse.Namespace) -> None:
    """Emit a compact <500-token session handoff snapshot for any AI tool or human workflow."""
    con, _, _ = ri.ensure_index()
    lim = max(1, int(args.limit))

    agg = con.execute(
        """
        SELECT
            COUNT(*) AS total_people,
            COALESCE(SUM(is_direct), 0) AS direct_ancestors,
            COALESCE(SUM(living), 0) AS living,
            COALESCE(SUM(probable_parents), 0) AS probable_parent_links,
            COALESCE(SUM(CASE WHEN is_direct=1 AND parent_count=0 THEN 1 ELSE 0 END), 0) AS brick_walls
        FROM people
        """
    ).fetchone()
    sources_cnt = con.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    local_scans_cnt = con.execute("SELECT COUNT(*) FROM local_files").fetchone()[0]
    ruled_out_cnt = con.execute("SELECT COUNT(*) FROM ledger_ruled_out").fetchone()[0]
    neg_arch_cnt = con.execute("SELECT COUNT(*) FROM ledger_archives").fetchone()[0]

    probable_rows = [
        dict(r)
        for r in con.execute(
            "SELECT id, name, gen FROM people WHERE probable_parents > 0 ORDER BY gen ASC, id ASC LIMIT ?",
            (lim,),
        ).fetchall()
    ]
    brick_rows = [
        dict(r)
        for r in con.execute(
            "SELECT id, name, gen, born, birthplace FROM people WHERE is_direct = 1 AND parent_count = 0 ORDER BY gen ASC, id ASC LIMIT ?",
            (lim,),
        ).fetchall()
    ]

    recent_log_headers: list[str] = []
    search_log = ROOT / "SEARCH_LOG.md"
    if search_log.exists():
        headings = [
            ln[3:].strip()
            for ln in search_log.read_text(encoding="utf-8", errors="replace").splitlines()
            if ln.startswith("## ")
        ]
        recent_log_headers = headings[-5:]

    git_info = _git_status_summary(ROOT)
    top_cap = min(5, lim)
    bn_res, _ = _load_bottlenecks_for_dir(ROOT)
    top_bottlenecks = bn_res["bottlenecks"][:top_cap]

    totals = {
        "total_people": int(agg["total_people"]),
        "direct_ancestors": int(agg["direct_ancestors"]),
        "living": int(agg["living"]),
        "sources": int(sources_cnt),
        "local_scans": int(local_scans_cnt),
        "probable_parent_links": int(agg["probable_parent_links"]),
        "brick_walls": int(agg["brick_walls"]),
    }
    ledger = {
        "ruled_out": int(ruled_out_cnt),
        "negative_archives": int(neg_arch_cnt),
    }

    payload: dict[str, Any] = {
        "totals": totals,
        "probable_parent_links": probable_rows,
        "top_bottlenecks": top_bottlenecks,
        "brick_walls": brick_rows,
        "recent_search_log": recent_log_headers,
        "ledger": ledger,
    }
    if git_info is not None:
        payload["git"] = git_info

    if args.json:
        output = json.dumps(payload, ensure_ascii=False, indent=2)
    else:
        lines = [
            "# Research Handoff Snapshot",
            (
                f"- **Totals:** {totals['total_people']} people "
                f"({totals['direct_ancestors']} direct, {totals['living']} living) · "
                f"{totals['sources']} sources · {totals['local_scans']} local scans · "
                f"{totals['probable_parent_links']} probable parent links · "
                f"{totals['brick_walls']} brick walls"
            ),
            f"- **Ledger:** {ledger['ruled_out']} ruled-out · {ledger['negative_archives']} negative archives",
        ]
        if git_info is not None:
            lines.append(f"- **Git:** `{git_info['branch']}` ({git_info['dirty_files']} dirty)")

        lines.append(f"\n## Open Probable Parent Links ({len(probable_rows)}/{totals['probable_parent_links']})")
        if probable_rows:
            for r in probable_rows:
                lines.append(f"- `{r['id']}` {r['name']} (Gen {r['gen']})")
        else:
            lines.append("- (none)")

        lines.append("\n=== LOAD-BEARING BOTTLENECKS ===")
        if top_bottlenecks:
            for b in top_bottlenecks:
                lines.append(
                    f"- [excl {b['exclusive_ancestors']}/{b['upstream_ancestors']}, d{b['min_depth']}] "
                    f"`{b['child_id']}` -> `{b['parent_id']}` [{b['status']}] ({b['ledger_status']})"
                )
        else:
            lines.append("- (none)")

        lines.append(f"\n## Direct-Ancestor Brick Walls ({len(brick_rows)}/{totals['brick_walls']})")
        if brick_rows:
            for r in brick_rows:
                meta = ", ".join(x for x in (r["born"], r["birthplace"]) if x)
                lines.append(f"- `{r['id']}` {r['name']} (Gen {r['gen']})" + (f" — {meta}" if meta else ""))
        else:
            lines.append("- (none)")

        if recent_log_headers:
            lines.append("\n## Recent Search Log")
            for h in recent_log_headers:
                lines.append(f"- {h}")

        output = "\n".join(lines)

    if args.out:
        out_p = pathlib.Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output + "\n", encoding="utf-8")
        print(f"Wrote handoff snapshot to {out_p}")
    else:
        print(output)


def _reconcile_media(con: sqlite3.Connection, limit: int) -> list[dict]:
    """Early-exit exact + aligned-4-gram blocked match (eliminates O(N*M) SQL LIKE scan)."""
    unref = con.execute(
        "SELECT path, person_hint, person_hint_norm, title_hint, tree "
        "FROM local_files WHERE is_referenced = 0 AND person_hint != ''"
    ).fetchall()
    if not unref:
        return []

    # Index the (typically smaller) unreferenced local_files by exact normalized hint and by needle 4-gram
    exact_by_hint: dict[str, list[int]] = {}
    long_by_4gram: dict[str, list[tuple[int, str]]] = {}
    short_long_fallback: list[tuple[int, str]] = []

    for idx, u in enumerate(unref):
        ph = u["person_hint"]
        exact_by_hint.setdefault(u["person_hint_norm"], []).append(idx)
        if len(ph) >= 8:
            needle = ph.strip().lower()
            if len(needle) >= 4:
                # Index each needle by its first 4-gram; any matching name_fold must contain it
                long_by_4gram.setdefault(needle[:4], []).append((idx, needle))
            else:
                short_long_fallback.append((idx, needle))

    has_long = bool(long_by_4gram)
    has_short_fb = bool(short_long_fallback)
    results: list[dict] = []

    # Stream people in exact final ORDER BY so we can stop as soon as `limit` matches are found!
    for p in con.execute(
        "SELECT id, name, name_fold, gen, lineage FROM people ORDER BY is_direct DESC, gen ASC, name ASC"
    ):
        nf = p["name_fold"] or ""
        matched_idxs: list[int] = []
        seen_idx: set[int] | None = None

        ex = exact_by_hint.get(nf)
        if ex:
            matched_idxs.extend(ex)
            seen_idx = set(ex)

        if has_long and len(nf) >= 8:
            # Check all 4-grams of nf that exist in long_by_4gram
            limit_j = len(nf) - 3
            for j in range(limit_j):
                cands = long_by_4gram.get(nf[j : j + 4])
                if cands:
                    for u_idx, needle in cands:
                        if seen_idx is not None and u_idx in seen_idx:
                            continue
                        if needle in nf:
                            if seen_idx is None:
                                seen_idx = set()
                            seen_idx.add(u_idx)
                            matched_idxs.append(u_idx)

        if has_short_fb:
            for u_idx, needle in short_long_fallback:
                if seen_idx is not None and u_idx in seen_idx:
                    continue
                if needle in nf:
                    if seen_idx is None:
                        seen_idx = set()
                    seen_idx.add(u_idx)
                    matched_idxs.append(u_idx)

        if matched_idxs:
            for u_idx in matched_idxs:
                u = unref[u_idx]
                results.append({
                    "id": p["id"],
                    "name": p["name"],
                    "gen": p["gen"],
                    "lineage": p["lineage"],
                    "path": u["path"],
                    "title_hint": u["title_hint"],
                    "tree": u["tree"],
                })
                if len(results) >= limit:
                    return results

    return results


def cmd_reconcile(args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    result: dict[str, Any] = {}

    if args.kind in ("all", "media"):
        result["unlinked_media_matches"] = _reconcile_media(con, args.limit)

    if args.kind in ("all", "ancestry"):
        # Two disjoint indexed top-K branches merged with UNION ALL (zero temp B-tree dedup, early-exit!)
        anc_gaps = con.execute(
            """
            SELECT id, name, gen, our_born, anc_born, our_died, anc_died, tree, pid
            FROM (
                SELECT * FROM (
                    SELECT p.id, p.name, p.gen, p.is_direct, p.born AS our_born, a.birth_date AS anc_born,
                           p.died AS our_died, a.death_date AS anc_died, a.tree, a.pid
                    FROM people p
                    CROSS JOIN ancestry_profiles a
                    WHERE a.name_fold = p.name_fold
                      AND ((p.born = '' AND a.birth_date != '')
                        OR (p.died = '' AND p.living = 0 AND a.death_date != ''))
                    ORDER BY p.is_direct DESC, p.gen ASC
                    LIMIT ?
                )
                UNION ALL
                SELECT * FROM (
                    SELECT p.id, p.name, p.gen, p.is_direct, p.born AS our_born, a.birth_date AS anc_born,
                           p.died AS our_died, a.death_date AS anc_died, a.tree, a.pid
                    FROM people p
                    CROSS JOIN ancestry_profiles a
                    WHERE a.name_suffix6 = p.name_suffix6
                      AND a.birth_year BETWEEN p.born_year - 1 AND p.born_year + 1
                      AND p.born_year IS NOT NULL AND a.birth_year IS NOT NULL
                      AND a.name_fold != p.name_fold
                      AND ((p.born = '' AND a.birth_date != '')
                        OR (p.died = '' AND p.living = 0 AND a.death_date != ''))
                    ORDER BY p.is_direct DESC, p.gen ASC
                    LIMIT ?
                )
            )
            ORDER BY is_direct DESC, gen ASC
            LIMIT ?
            """,
            (args.limit, args.limit, args.limit),
        ).fetchall()
        result["ancestry_date_enrichment"] = [dict(r) for r in anc_gaps]

    if args.kind in ("all", "sources"):
        # Direct ancestors with only external sources (grouped by domain)
        ext_anc = con.execute(
            """
            SELECT p.id, p.name, p.gen, s.id AS source_id, s.domain, s.url
            FROM people p
            JOIN person_sources ps ON ps.person_id = p.id
            JOIN sources s ON s.id = ps.source_id
            WHERE p.is_direct = 1 AND p.local_source_count = 0 AND s.is_local = 0 AND s.url LIKE 'http%'
            ORDER BY p.gen ASC, p.name ASC
            LIMIT ?
            """,
            (args.limit,),
        ).fetchall()
        result["external_only_direct_sources"] = [dict(r) for r in ext_anc]

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    if "unlinked_media_matches" in result:
        rows = result["unlinked_media_matches"]
        print(f"=== UNLINKED LOCAL MEDIA MATCHING people.json ({len(rows)} shown) ===")
        for r in rows:
            print(f"  Gen {r['gen']} [{r['id']}] {r['name']} <- {r['path']} ({r['title_hint']})")
    if "ancestry_date_enrichment" in result:
        rows = result["ancestry_date_enrichment"]
        print(f"\n=== ANCESTRY EXPORTS WITH FULLER DATES THAN people.json ({len(rows)} shown) ===")
        for r in rows:
            print(f"  Gen {r['gen']} [{r['id']}] {r['name']} ({r['tree']}:{r['pid']}): born {r['our_born'] or '?'} -> {r['anc_born']}; died {r['our_died'] or '?'} -> {r['anc_died']}")
    if "external_only_direct_sources" in result:
        rows = result["external_only_direct_sources"]
        print(f"\n=== DIRECT ANCESTORS WITH EXTERNAL-ONLY SOURCES ({len(rows)} shown) ===")
        for r in rows:
            print(f"  Gen {r['gen']} [{r['id']}] {r['name']} -> [{r['source_id']}] ({r['domain']})")


def cmd_plan(args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    folded_groups = _load_folded_variants(con=con)
    where_parts = ["1=1"]
    params: list[Any] = []

    if args.mode == "news-careers":
        where_parts.append("is_child = 0")
        if not getattr(args, "include_checked", False):
            where_parts.append("id NOT IN (SELECT person_id FROM ledger_checked_news_careers)")
    else:
        where_parts.append("living = 0")
        where_parts.append("is_child = 0")
    if args.direct:
        where_parts.append("is_direct = 1")
    if args.lineage:
        where_parts.append("lineage = ?")
        params.append(args.lineage.lower())
    if args.country:
        where_parts.append("LOWER(birth_country) = ?")
        params.append(args.country.lower())
    if args.gen is not None:
        where_parts.append("gen = ?")
        params.append(args.gen)
    if args.missing == "born":
        where_parts.append("born = '' AND living = 0")
    elif args.missing == "died":
        where_parts.append("died = '' AND living = 0")
    elif args.missing == "buried":
        where_parts.append("buried = '' AND living = 0")
    elif args.missing == "birthplace":
        where_parts.append("birthplace = '' AND living = 0")
    elif args.missing == "parents":
        where_parts.append("parent_count = 0 AND living = 0")
    elif args.missing == "probable":
        where_parts.append("probable_parents > 0")
    elif args.missing == "local_scan":
        where_parts.append("local_source_count = 0 AND living = 0")
    elif args.missing == "career":
        where_parts.append("career_count = 0 AND is_child = 0")
    elif args.missing == "news":
        where_parts.append("news_count = 0 AND is_child = 0")
    if args.where:
        if _SQL_UNSAFE_RE.search(args.where):
            sys.exit("Refused unsafe SQL in --where.")
        where_parts.append(f"({args.where})")

    order_sql = "living DESC, COALESCE(died_year, 2026) DESC, gen ASC, name ASC" if args.mode == "news-careers" else "is_direct DESC, gen ASC, name ASC"
    sql = f"SELECT * FROM people WHERE {' AND '.join(where_parts)} ORDER BY {order_sql} LIMIT ?"
    params.append(args.limit)
    rows = con.execute(sql, params).fetchall()

    # Batch-fetch existing_sources for all targets in news-careers mode (eliminates N+1 queries)
    sources_by_pid: dict[str, list[dict]] = {}
    if args.mode == "news-careers" and rows:
        pids = [p["id"] for p in rows]
        for i in range(0, len(pids), 500):
            chunk = pids[i : i + 500]
            ph = ",".join("?" * len(chunk))
            for r in con.execute(
                f"SELECT ps.person_id, s.id, s.title, s.url FROM person_sources ps "
                f"JOIN sources s ON s.id=ps.source_id WHERE ps.person_id IN ({ph}) ORDER BY s.id",
                chunk,
            ).fetchall():
                if not is_private_site_source(r["id"], r["title"]):
                    sources_by_pid.setdefault(r["person_id"], []).append(
                        {"id": r["id"], "title": r["title"], "url": r["url"]}
                    )

    # Memoize surname variant expansion and FTS5 ledger alert lookups across targets
    variants_cache: dict[str, list[str]] = {}
    alerts_cache: dict[tuple[str, ...], list[str]] = {}

    targets = []
    for p in rows:
        raw_p = json.loads(p["raw_json"]) if "raw_json" in p.keys() and p["raw_json"] else {}
        given, surname = split_name(p["name"], name_order=raw_p.get("name_order"))
        if surname:
            variants = variants_cache.get(surname)
            if variants is None:
                variants = expand_terms(surname, folded_groups=folded_groups)
                variants_cache[surname] = variants
        else:
            variants = []

        alerts: list[str] = []
        if surname and (len(surname) >= 4 or len(variants) > 1 or _CJK_RE.search(surname)):
            # Exclude ultra-common given names (like "jose") when matching ledger alerts by surname
            alert_terms = tuple(v for v in (variants or [ri.fold(surname)]) if v not in ("jose", "joes", "anna", "maria"))
            if alert_terms:
                cached = alerts_cache.get(alert_terms)
                if cached is None:
                    fq = ri.fts_query_for_terms(list(alert_terms))
                    cached = [
                        r["title"] for r in con.execute(
                            "SELECT title FROM fts_all WHERE entity_type IN ('ruled_out','negative_archive') AND fts_all MATCH ? LIMIT 3",
                            (fq,),
                        ).fetchall()
                    ]
                    alerts_cache[alert_terms] = cached
                alerts = cached
        entry = {
            "id": p["id"],
            "name": p["name"],
            "gen": p["gen"],
            "lineage": p["lineage"],
            "is_direct": bool(p["is_direct"]),
            "living": bool(p["living"]),
            "born": p["born"],
            "birthplace": p["birthplace"],
            "died": p["died"],
            "surname_variants": variants,
            "ledger_alerts": alerts,
            "search_urls": build_news_career_urls(p) if args.mode == "news-careers" else build_archive_urls(p),
        }
        if args.mode != "news-careers":
            ctry = p["birth_country"] or ri.infer_country(p["birthplace"] or "") or ""
            entry["baseline_archives"] = _match_baseline_archives(ctry, p["birthplace"] or "", ledger=_load_ledger_dict(), limit=6)
        if args.mode == "news-careers":
            raw_p = json.loads(p["raw_json"])
            entry["tier"] = classify_news_career_tier(p)
            entry["existing_notes"] = raw_p.get("notes", []) + raw_p.get("public_notes", [])
            entry["existing_careers"] = raw_p.get("careers", [])
            entry["existing_news"] = raw_p.get("news", [])
            entry["existing_sources"] = sources_by_pid.get(p["id"], [])
        targets.append(entry)

    if args.shards and args.shards > 1:
        shards = [targets[i:: args.shards] for i in range(args.shards)]
        payload = {"total_targets": len(targets), "shard_count": len(shards), "baseline_notice": _BASELINE_NOTICE, "shards": shards}
    else:
        payload = {"total_targets": len(targets), "baseline_notice": _BASELINE_NOTICE, "targets": targets}

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print(f"=== RESEARCH PLAN ({len(targets)} targets) ===")
    for t in targets:
        tag = "DIRECT" if t["is_direct"] else "collat"
        print(f"\n[{tag}] Gen {t['gen']} | [{t['id']}] {t['name']} (b. {t['born'] or '?'}, d. {t['died'] or '?'}, {t['birthplace'] or '?'})")
        if len(t["surname_variants"]) > 1:
            print(f"  Variants: {', '.join(t['surname_variants'])}")
        if t["ledger_alerts"]:
            print(f"  Ledger alerts: {'; '.join(t['ledger_alerts'])}")
        for k, u in t["search_urls"].items():
            print(f"  {k}: {u}")


def _apply_patches(patches: list[dict], dry_run: bool, no_rebuild: bool, shard_strict: bool = False) -> None:
    """Apply one or more JSON patches atomically with deduplication and privacy guards."""
    p_path = ROOT / "people.json"
    s_path = ROOT / "sources.json"
    l_path = ROOT / "research_ledger.json"

    people: list[dict] = json.loads(p_path.read_text(encoding="utf-8"))
    sources: dict[str, dict] = json.loads(s_path.read_text(encoding="utf-8"))
    ledger: dict[str, Any] = json.loads(l_path.read_text(encoding="utf-8")) if l_path.exists() else {}
    by = {p["id"]: p for p in people}
    url_to_sid = {s.get("url", "").strip(): sid for sid, s in sources.items() if s.get("url", "").strip()}
    sid_remap: dict[str, str] = {}
    summary: list[str] = []
    ledger_changed = False
    log_entries: list[dict] = []

    for patch in patches:
        # 1. Upsert sources (auto-deduplicating identical URLs across parallel shards)
        for sid, sdata in (patch.get("upsert_sources") or {}).items():
            url = (sdata.get("url") or "").strip()
            lf = (sdata.get("local_file") or "").strip()
            if "private_archive" in url.lower() or "private_archive" in lf.lower():
                sys.exit(f"ABORT: source {sid!r} must not reference private_archive/")
            if url.startswith(("documents/", "ancestry/")) and not (ROOT / url).exists():
                sys.exit(f"ABORT: source {sid!r} references missing local file {url!r}")
            if lf.startswith(("documents/", "ancestry/")) and not (ROOT / lf).exists():
                sys.exit(f"ABORT: source {sid!r} references missing local_file {lf!r}")
            if sid not in sources and url and url in url_to_sid:
                sid_remap[sid] = url_to_sid[url]
                summary.append(f"source deduped: {sid} -> {url_to_sid[url]}")
                continue
            if sid in sources:
                sources[sid].update(sdata)
                summary.append(f"source updated: {sid}")
            else:
                sources[sid] = sdata
                if url:
                    url_to_sid[url] = sid
                summary.append(f"source added: {sid}")

        # 2. Upsert / merge people (non-destructive deduped merge for all list/dict fields)
        for item in (patch.get("upsert_people") or []):
            pid = item.get("id")
            if not pid:
                sys.exit("ABORT: upsert_people entry missing 'id'")
            if shard_strict:
                extra_keys = sorted(set(item.keys()) - {"id", "careers", "news", "sources"})
                if extra_keys:
                    sys.exit(f"ABORT (--shard-strict): upsert_people {pid!r} has disallowed key(s): {extra_keys}")
                if pid not in by:
                    sys.exit(f"ABORT (--shard-strict): upsert_people {pid!r} does not exist in people.json")
            # Remap any deduplicated source IDs
            if "sources" in item:
                item["sources"] = [sid_remap.get(s, s) for s in item["sources"]]
            for c in item.get("careers", []):
                if c.get("source"):
                    c["source"] = sid_remap.get(c["source"], c["source"])
            for ed in item.get("education", []):
                if ed.get("source"):
                    ed["source"] = sid_remap.get(ed["source"], ed["source"])
            for nw in item.get("news", []):
                if nw.get("source"):
                    nw["source"] = sid_remap.get(nw["source"], nw["source"])
            for mg in item.get("migrations", []):
                if mg.get("sources"):
                    mg["sources"] = [sid_remap.get(s, s) for s in mg["sources"]]

            if pid in by:
                cur = by[pid]
                for k, v in item.items():
                    if k == "id":
                        continue
                    if k in ("notes", "public_notes", "sources", "siblings", "tags"):
                        existing = cur.setdefault(k, [])
                        seen_x = set(existing)
                        for x in v:
                            if x not in seen_x:
                                existing.append(x)
                                seen_x.add(x)
                    elif k == "other_names":
                        existing = cur.setdefault("other_names", [])
                        seen = {(ri.fold(o.get("name")), ri.fold(o.get("where"))) for o in existing}
                        for o in v:
                            key = (ri.fold(o.get("name")), ri.fold(o.get("where")))
                            if key not in seen:
                                existing.append(o)
                                seen.add(key)
                    elif k == "careers":
                        existing = cur.setdefault("careers", [])
                        seen = {(ri.fold(c.get("role")), ri.fold(c.get("org")), ri.fold(c.get("years"))) for c in existing}
                        for c in v:
                            key = (ri.fold(c.get("role")), ri.fold(c.get("org")), ri.fold(c.get("years")))
                            if key not in seen:
                                existing.append(c)
                                seen.add(key)
                            if c.get("source") and c["source"] not in cur.setdefault("sources", []):
                                cur["sources"].append(c["source"])
                    elif k == "education":
                        existing = cur.setdefault("education", [])
                        seen = {(ri.fold(e.get("school")), ri.fold(e.get("program")), ri.fold(e.get("years"))) for e in existing}
                        for e in v:
                            key = (ri.fold(e.get("school")), ri.fold(e.get("program")), ri.fold(e.get("years")))
                            if key not in seen:
                                existing.append(e)
                                seen.add(key)
                            if e.get("source") and e["source"] not in cur.setdefault("sources", []):
                                cur["sources"].append(e["source"])
                    elif k == "news":
                        existing = cur.setdefault("news", [])
                        seen_u = {(nw.get("url") or "").strip().rstrip("/") for nw in existing if nw.get("url")}
                        seen_t = {(ri.fold(nw.get("title")), ri.fold(nw.get("publication")), ri.fold(nw.get("date"))): nw for nw in existing}
                        for nw in v:
                            raw_nu = (nw.get("url") or "").strip()
                            nu = raw_nu.rstrip("/")
                            tk = (ri.fold(nw.get("title")), ri.fold(nw.get("publication")), ri.fold(nw.get("date")))
                            if nu and nu in seen_u:
                                continue
                            if tk in seen_t:
                                old = seen_t[tk]
                                old_nu = (old.get("url") or "").strip().rstrip("/")
                                if raw_nu and (not old_nu or (nu.startswith(old_nu) and len(nu) > len(old_nu))):
                                    old["url"] = raw_nu
                                    seen_u.add(nu)
                                    if nw.get("source") and nw["source"] not in cur.setdefault("sources", []):
                                        cur["sources"].append(nw["source"])
                                    summary.append(f"news url upgraded: {pid} -> {raw_nu}")
                                continue
                            existing.append(nw)
                            if nu:
                                seen_u.add(nu)
                            seen_t[tk] = nw
                            if nw.get("source") and nw["source"] not in cur.setdefault("sources", []):
                                cur["sources"].append(nw["source"])
                    elif k in ("parents", "spouses"):
                        existing = cur.setdefault(k, [])
                        idx_map = {r["id"]: r for r in existing}
                        for r in v:
                            if r["id"] in idx_map:
                                idx_map[r["id"]].update(r)
                            else:
                                existing.append(r)
                    elif k == "migrations":
                        gc_apply = _geocoder()
                        merged_migs, m_added, m_upg = _mig().merge_migrations_list(cur.get("migrations") or [], v, gc_apply)
                        cur["migrations"] = merged_migs
                        for m in v:
                            if isinstance(m, dict):
                                for msid in m.get("sources") or ():
                                    if msid not in cur.setdefault("sources", []):
                                        cur["sources"].append(msid)
                        if m_added or m_upg:
                            summary.append(f"migrations merged ({pid}): +{m_added} added, {m_upg} upgraded")
                    elif k == "attributes":
                        cur.setdefault("attributes", {}).update(v)
                    else:
                        cur[k] = v
                summary.append(f"person merged: {pid}")
            else:
                people.append(item)
                by[pid] = item
                summary.append(f"person added: {pid}")

        # 3. Batch link upgrades
        for up in (patch.get("upgrade_links") or []):
            pid = up.get("person_id") or up["person"]
            target_id = up.get("target_id") or up["target"]
            rel_field = up.get("rel_type") or up.get("field") or "parents"
            new_status = up.get("status", "confirmed")
            if pid not in by:
                sys.exit(f"ABORT: upgrade_links unknown person_id {pid!r}")
            found = False
            for r in by[pid].get(rel_field, []):
                if r["id"] == target_id:
                    r["status"] = new_status
                    found = True
            if not found:
                by[pid].setdefault(rel_field, []).append({"id": target_id, "status": new_status})
            if up.get("source"):
                sid = sid_remap.get(up["source"], up["source"])
                slist = by[pid].setdefault("sources", [])
                if sid not in slist:
                    slist.append(sid)
            summary.append(f"link upgraded: {pid}.{rel_field}->{target_id} [{new_status}]")

        # 4. Ledger updates (deduped)
        add_led = patch.get("add_ledger") or {}
        if add_led:
            ledger_changed = True
            existing_ex = {
                (ri.fold(e.get("target")), ri.fold(e.get("archive")))
                for e in ledger.get("exhausted_searches", [])
            }
            for e in add_led.get("exhausted_searches", []):
                key = (ri.fold(e.get("target")), ri.fold(e.get("archive")))
                if key not in existing_ex:
                    ledger.setdefault("exhausted_searches", []).append(e)
                    existing_ex.add(key)
                    summary.append(f"ledger exhausted_search added: {e.get('target')}")
            existing_ro = {ri.fold(r.get("name")) for r in ledger.get("ruled_out", [])}
            for r in add_led.get("ruled_out", []):
                if ri.fold(r.get("name")) not in existing_ro:
                    ledger.setdefault("ruled_out", []).append(r)
                    existing_ro.add(ri.fold(r.get("name")))
                    summary.append(f"ledger ruled_out added: {r.get('name')}")
            existing_na = {ri.fold(n.get("archive")) for n in ledger.get("negative_archives", [])}
            for n in add_led.get("negative_archives", []):
                if ri.fold(n.get("archive")) not in existing_na:
                    ledger.setdefault("negative_archives", []).append(n)
                    existing_na.add(ri.fold(n.get("archive")))
                    summary.append(f"ledger negative_archive added: {n.get('archive')}")
            for k, vals in (add_led.get("spelling_variants") or {}).items():
                cur_v = ledger.setdefault("spelling_variants", {}).setdefault(k, [])
                for v in vals:
                    if v not in cur_v:
                        cur_v.append(v)
                summary.append(f"ledger spelling_variants updated: {k}")
            for cpid, cinfo in (add_led.get("checked_news_careers") or {}).items():
                if not isinstance(cinfo, dict):
                    sys.exit(f"ABORT: checked_news_careers[{cpid!r}] must be an object")
                ledger.setdefault("checked_news_careers", {})[cpid] = cinfo
                summary.append(f"ledger checked_news_careers updated: {cpid}")
            existing_da = {
                (d.get("url", "").strip().rstrip("/").lower() or ri.fold(d.get("archive")))
                for d in ledger.get("discovered_archives", [])
                if isinstance(d, dict)
            }
            for da in add_led.get("discovered_archives", []):
                if not isinstance(da, dict) or not (da.get("archive") or da.get("url")):
                    sys.exit("ABORT: discovered_archives entry must be an object with 'archive' or 'url'")
                dkey = da.get("url", "").strip().rstrip("/").lower() or ri.fold(da.get("archive"))
                if dkey not in existing_da:
                    ledger.setdefault("discovered_archives", []).append(da)
                    existing_da.add(dkey)
                    summary.append(f"ledger discovered_archive added: {da.get('archive') or da.get('url')}")

        if patch.get("append_search_log"):
            log_entries.append(patch["append_search_log"])
            summary.append(f"SEARCH_LOG.md append: {patch['append_search_log'].get('heading', '(untitled)')}")

    # 5. Auto-wire reciprocal spouses & siblings (O(N + E) via prebuilt adjacency sets)
    spouse_sets = {p["id"]: {x["id"] for x in p.get("spouses", ())} for p in people}
    sibling_sets = {p["id"]: set(p.get("siblings", ())) for p in people}
    for p in people:
        pid = p["id"]
        for r in p.get("spouses", ()):
            oid = r["id"]
            o = by.get(oid)
            if o and pid not in spouse_sets[oid]:
                nr = {"id": pid, "status": r.get("status", "confirmed")}
                if r.get("divorced"):
                    nr["divorced"] = True
                if r.get("partner"):
                    nr["partner"] = True
                o.setdefault("spouses", []).append(nr)
                spouse_sets[oid].add(pid)
                summary.append(f"auto-reciprocal spouse: {oid} -> {pid}")
        for sib in p.get("siblings", ()):
            o = by.get(sib)
            if o and pid not in sibling_sets[sib]:
                o.setdefault("siblings", []).append(pid)
                sibling_sets[sib].add(pid)
                summary.append(f"auto-reciprocal sibling: {sib} -> {pid}")

    # 6. Pre-commit validation (references + privacy + careers/news schema)
    errors = []
    for p in people:
        pid = p["id"]
        if not p.get("sources"):
            errors.append(f"{pid}: missing sources")
        for sid in p.get("sources", []):
            if sid not in sources:
                errors.append(f"{pid}: unknown source {sid}")
        for k in ("parents", "spouses"):
            for r in p.get(k, []):
                if r["id"] not in by:
                    errors.append(f"{pid}.{k}: unknown id {r['id']}")
                if r.get("status") not in ("confirmed", "probable", "unproven"):
                    errors.append(f"{pid}.{k}({r['id']}): invalid status {r.get('status')}")
        born_val = p.get("born", "")
        if p.get("living") and born_val and (
            MONTH_RE.search(born_val) or re.search(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", born_val)
        ):
            errors.append(f"Privacy violation: living {pid} has exact month/day DOB ({born_val!r})")
        if p.get("under13"):
            for forb in ("born", "birthplace", "died", "buried", "careers", "education", "news", "migrations"):
                if p.get(forb):
                    errors.append(f"Privacy violation: under13 {pid} has forbidden field {forb}")
        errors.extend(validate_careers_news_person(p, sources, ROOT))
        errors.extend(_mig().validate_person_migrations(p, sources, _RULES))
    if errors:
        sys.exit("ABORT (validation failed; 0 files modified):\n  - " + "\n  - ".join(errors))

    if dry_run:
        print(f"DRY-RUN PASSED ({len(patches)} patch(es), {len(summary)} change(s); 0 files modified):")
        for s in summary[:40]:
            print(f"  - {s}")
        if len(summary) > 40:
            print(f"  ... +{len(summary) - 40} more")
        return

    p_path.write_text(json.dumps(people, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    s_path.write_text(json.dumps(sources, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if ledger_changed:
        l_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if log_entries:
        sl_path = ROOT / "SEARCH_LOG.md"
        chunks = []
        for le in log_entries:
            lines = ["", f"## {le.get('heading', '(untitled)')}", "| Where | Query / Scope | Result |", "| --- | --- | --- |"]
            for row in le.get("rows", []):
                w = str(row.get("where", "")).replace("|", "\\|")
                q = str(row.get("query", "")).replace("|", "\\|")
                r = str(row.get("result", "")).replace("|", "\\|")
                lines.append(f"| {w} | {q} | {r} |")
            chunks.append("\n".join(lines))
        existing_sl = sl_path.read_text(encoding="utf-8").rstrip() if sl_path.exists() else "# Search Log"
        sl_path.write_text(existing_sl + "\n" + "\n".join(chunks) + "\n", encoding="utf-8")

    print(f"APPLIED {len(patches)} patch(es), {len(summary)} change(s).")
    if not no_rebuild:
        _, _, dt = ri.ensure_index()
        print(f"Refreshed research.db in {dt * 1000:.1f} ms. Run `python3 research.py --data . verify` before committing.")


APPLY_PATCH_SCHEMA = {
    "upsert_sources": {
        "src_example_obit": {
            "title": "Newspaper obituary (Archive Name, 1953)",
            "url": "https://example.org/record/123",
        }
    },
    "upsert_people": [
        {
            "id": "ancestor_id",
            "name": "Full Name",
            "gen": 3,
            "living": False,
            "born": "1885",
            "died": "1953",
            "birthplace": "Town, Region, Country",
            "parents": [{"id": "parent_id", "status": "confirmed"}],
            "spouses": [{"id": "spouse_id", "status": "confirmed"}],
            "sources": ["src_example_obit"],
        }
    ],
    "upgrade_links": [
        {
            "person_id": "child_id",
            "rel_type": "parents",
            "target_id": "parent_id",
            "status": "confirmed",
            "source": "src_example_obit",
        }
    ],
    "add_ledger": {
        "exhausted_searches": [
            {
                "target": "Ancestor Name",
                "archive": "Specific Collection / Volume / Year Range",
                "result": "0 hits",
                "gap_or_next": "Check parish books",
                "unexplored_channels": ["religious_parish", "property_probate_court"],
            }
        ],
        "negative_archives": [
            {
                "archive": "Specific Collection / Volume / Year Range",
                "branch": "surname",
                "target": "parents",
                "status": "exhausted_negative",
                "gap_or_next": "...",
                "unexplored_channels": ["religious_parish", "newspapers_directories"],
            }
        ],
        "discovered_archives": [
            {
                "archive": "Regional Archive or Index Name",
                "url": "https://archive.example.org/",
                "region": "State/Province, Country",
                "channels": ["religious_parish"],
                "notes": "Digitized congregation registers 1844-1936",
            }
        ],
        "ruled_out": [
            {"name": "Lookalike Name (1880)", "branch": "surname", "reason": "Different parents", "keywords": ["Lookalike"]}
        ],
        "spelling_variants": {"Surname": ["Surname", "Variant"]},
        "checked_news_careers": {
            "ancestor_id": {"checked": "2026-12-31", "tier": "modern", "status": "no_hits", "notes": "..."}
        },
    },
    "append_search_log": {
        "heading": "2026-12-31 — Ancestor pass",
        "rows": [{"where": "Trove", "query": "\"Full Name\"", "result": "Found obituary"}],
    },
}


def cmd_apply(args: argparse.Namespace) -> None:
    """Transactional, privacy-enforced, reciprocal-link-safe batch capture engine."""
    if getattr(args, "schema", False):
        print(json.dumps(APPLY_PATCH_SCHEMA, indent=2, ensure_ascii=False))
        return
    if not args.patch:
        sys.exit("Usage: python3 research.py apply <patch.json|-> (or --schema to print the patch template)")
    raw = sys.stdin.read() if args.patch == "-" else pathlib.Path(args.patch).read_text(encoding="utf-8")
    _apply_patches([json.loads(raw)], args.dry_run, args.no_rebuild, shard_strict=getattr(args, "shard_strict", False))


def cmd_apply_dir(args: argparse.Namespace) -> None:
    """Atomically merge all *.json swarm worker patches from a directory (zero git conflicts)."""
    d = pathlib.Path(args.dir)
    if not d.is_dir():
        sys.exit(f"Not a directory: {d}")
    files = sorted(d.glob("*.json"))
    if not files:
        sys.exit(f"No *.json patch files found in {d}")
    patches = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    print(f"Loaded {len(files)} swarm patch files from {d}")
    _apply_patches(patches, args.dry_run, args.no_rebuild, shard_strict=getattr(args, "shard_strict", False))


def cmd_queue(args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    where_p = ["probable_parents > 0"]
    where_w = ["parent_count = 0", "child_count > 0", "living = 0"]
    params_p: list[Any] = []
    params_w: list[Any] = []

    if args.direct:
        where_p.append("is_direct = 1")
        where_w.append("is_direct = 1")
    if args.gen is not None:
        where_p.append("gen = ?")
        where_w.append("gen = ?")
        params_p.append(args.gen)
        params_w.append(args.gen)
    if args.branch:
        b = f"%{ri.fold(args.branch)}%"
        cond = "(lineage LIKE ? OR name_fold LIKE ? OR LOWER(birthplace) LIKE ?)"
        where_p.append(cond)
        where_w.append(cond)
        params_p.extend([b, b, b])
        params_w.extend([b, b, b])

    prob = con.execute(
        f"SELECT id, name, gen, is_direct FROM people WHERE {' AND '.join(where_p)} ORDER BY is_direct DESC, gen ASC, name ASC",
        params_p,
    ).fetchall()
    print(f"=== PROBABLE / UNPROVEN PARENT LINKS ({len(prob)} people) ===")
    prob_shown = prob[: args.limit]
    pars_by_pid: dict[str, list[sqlite3.Row]] = {}
    if prob_shown:
        pids = [p["id"] for p in prob_shown]
        for i in range(0, len(pids), 500):
            chunk = pids[i : i + 500]
            ph = ",".join("?" * len(chunk))
            for r in con.execute(
                f"SELECT r.src_id, r.dst_id, r.status, pp.name FROM relations r "
                f"LEFT JOIN people pp ON pp.id=r.dst_id "
                f"WHERE r.src_id IN ({ph}) AND r.rel_type='parent' AND r.status IN ('probable','unproven')",
                chunk,
            ).fetchall():
                pars_by_pid.setdefault(r["src_id"], []).append(r)
    for p in prob_shown:
        tag = "DIRECT" if p["is_direct"] else "collat"
        pars = pars_by_pid.get(p["id"], ())
        pnames = ", ".join(f"{r['name'] or r['dst_id']} [{r['status']}]" for r in pars)
        print(f"  [{tag}] Gen {p['gen']:2d} | [{p['id']}] {p['name']} -> {pnames}")
    if len(prob) > args.limit:
        print(f"  ... +{len(prob) - args.limit} more")

    walls = con.execute(
        f"SELECT id, name, gen, is_direct, born, birthplace FROM people WHERE {' AND '.join(where_w)} ORDER BY is_direct DESC, gen ASC, name ASC",
        params_w,
    ).fetchall()
    print(f"\n=== BRICK-WALL ANCESTORS (0 parents, direct first: {len(walls)}) ===")
    for p in walls[: args.limit]:
        tag = "DIRECT" if p["is_direct"] else "collat"
        print(f"  [{tag}] Gen {p['gen']:2d} | [{p['id']}] {p['name']} (b. {p['born'] or '?'}) {p['birthplace']}")
    if len(walls) > args.limit:
        print(f"  ... +{len(walls) - args.limit} more")

    arch_sql = "SELECT * FROM ledger_archives"
    arch_params: list[Any] = []
    if args.branch:
        b = f"%{ri.fold(args.branch)}%"
        arch_sql += " WHERE LOWER(branch) LIKE ? OR LOWER(archive) LIKE ? OR LOWER(target) LIKE ?"
        arch_params.extend([b, b, b])
    negs = con.execute(arch_sql, arch_params).fetchall()
    print(f"\n=== KNOWN ARCHIVE WINDOWS & GAPS ({len(negs)}) ===")
    for n in negs[: args.limit]:
        print(f"  [{n['branch']}] {n['target']} -> {n['gap_or_next']}")

    bn_res, by_id = _load_bottlenecks_for_dir(ROOT, gen_filter=args.gen)
    bn_rows = bn_res["bottlenecks"]
    if args.branch:
        bf = ri.fold(args.branch)
        bn_rows = [
            b
            for b in bn_rows
            if bf in ri.fold(b["lineage"])
            or bf in ri.fold(b["child_name"])
            or bf in ri.fold(b["parent_name"])
            or bf in ri.fold(b["child_id"])
            or bf in ri.fold(b["parent_id"])
            or bf in ri.fold((by_id.get(b["child_id"]) or {}).get("birthplace", ""))
            or bf in ri.fold((by_id.get(b["parent_id"]) or {}).get("birthplace", ""))
        ]
    print(f"\n=== LOAD-BEARING BOTTLENECKS ({len(bn_rows)}) ===")
    for b in bn_rows[: args.limit]:
        cg = b["child_gen"] if b["child_gen"] is not None else "?"
        print(
            f"  [excl {b['exclusive_ancestors']:2d} / tot {b['upstream_ancestors']:2d} | d{b['min_depth']}] "
            f"Gen {str(cg):>2s} | [{b['child_id']}] {b['child_name']} -> {b['parent_name']} "
            f"[{b['status']}] ({b['ledger_status']})"
        )
    if len(bn_rows) > args.limit:
        print(f"  ... +{len(bn_rows) - args.limit} more")


def cmd_bottlenecks(args: argparse.Namespace) -> None:
    data_dir = pathlib.Path(args.data).resolve() if args.data else ROOT
    roots_list: list[str] = []
    for group in (args.root or ()):
        for item in group:
            for tok in item.split(","):
                tok = tok.strip()
                if tok:
                    roots_list.append(tok)

    res, _ = _load_bottlenecks_for_dir(
        data_dir,
        roots=roots_list or None,
        include_thin=bool(args.include_thin),
        thin_max_sources=args.thin_max_sources,
        status_filter=args.status,
        lineage_filter=args.lineage,
        gen_filter=args.gen,
    )
    lim = max(0, int(args.limit))
    all_rows = res["bottlenecks"]
    shown = all_rows[:lim]

    if args.json:
        payload = {
            "roots": res["roots"],
            "reachable_ancestors": res["reachable_ancestors"],
            "total_edges_audited": res["total_edges_audited"],
            "total_bottlenecks": len(all_rows),
            "bottlenecks": shown,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print(
        f"=== LOAD-BEARING BOTTLENECKS ({len(shown)}/{len(all_rows)} shown | "
        f"roots: {', '.join(res['roots']) or '(none)'} | "
        f"{res['reachable_ancestors']} reachable ancestors, {res['total_edges_audited']} edges audited) ==="
    )
    if not shown:
        print("  (no qualifying bottleneck links found)")
        return

    rows_fmt = []
    for idx, b in enumerate(shown, 1):
        edge_lbl = f"{b['child_name']} [{b['child_id']}] -> {b['parent_name']} [{b['parent_id']}]"
        nxt = b["next_question"]
        if len(nxt) > 72:
            nxt = nxt[:69] + "..."
        led_nxt = f"({b['ledger_status']}) {nxt}"
        rows_fmt.append((
            str(idx),
            str(b["exclusive_ancestors"]),
            str(b["upstream_ancestors"]),
            str(b["min_depth"]),
            b["status"],
            edge_lbl,
            led_nxt,
        ))
    headers = ("Rank", "Exclusive", "Total", "Depth", "Status", "Child -> Parent", "Ledger / Next")
    widths = [max(len(h), max(len(r[i]) for r in rows_fmt)) for i, h in enumerate(headers)]
    widths[5] = min(widths[5], 54)
    print(" | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)))
    print("-+-".join("-" * widths[i] for i in range(len(headers))))
    for r in rows_fmt:
        cells = [
            r[0].rjust(widths[0]),
            r[1].rjust(widths[1]),
            r[2].rjust(widths[2]),
            r[3].rjust(widths[3]),
            r[4].ljust(widths[4]),
            (r[5][: widths[5] - 3] + "..." if len(r[5]) > widths[5] else r[5]).ljust(widths[5]),
            r[6],
        ]
        print(" | ".join(cells))


def cmd_audit(_args: argparse.Namespace) -> None:
    con, _, _ = ri.ensure_index()
    issues = 0

    asym = con.execute(
        """
        SELECT r1.rel_type, r1.src_id, r1.dst_id
        FROM relations r1
        WHERE r1.rel_type IN ('spouse', 'sibling')
          AND NOT EXISTS (
            SELECT 1 FROM relations r2
            WHERE r2.rel_type = r1.rel_type AND r2.src_id = r1.dst_id AND r2.dst_id = r1.src_id
          )
        """
    ).fetchall()
    if asym:
        issues += len(asym)
        print(f"[WARN] Asymmetric links ({len(asym)}) — run `python3 research.py fix-links`:")
        for r in asym[:10]:
            print(f"  {r['rel_type']}: {r['src_id']} -> {r['dst_id']}")
    else:
        print("[OK] All spouse and sibling links are reciprocal.")

    priv = []
    for p in con.execute("SELECT id, born, birthplace, died, buried, living, under13, is_child, career_count, news_count FROM people WHERE living=1 OR under13=1 OR is_child=1").fetchall():
        if p["living"] and MONTH_RE.search(p["born"] or ""):
            priv.append(f"{p['id']}: living exact month/day DOB ({p['born']!r})")
        if p["under13"]:
            for forb in ("born", "birthplace", "died", "buried"):
                if p[forb]:
                    priv.append(f"{p['id']}: under13 has {forb}={p[forb]!r}")
        if p["is_child"] and (p["career_count"] or p["news_count"]):
            priv.append(f"{p['id']}: child/under13 has career_count={p['career_count']}, news_count={p['news_count']}")

    cn_rows = con.execute("SELECT raw_json FROM people WHERE career_count>0 OR news_count>0").fetchall()
    sources_map = {
        r["id"]: {"title": r["title"], "url": r["url"], "local_file": r["local_file"]}
        for r in con.execute("SELECT id, title, url, local_file FROM sources").fetchall()
    }
    if cn_rows:
        for row in cn_rows:
            priv.extend(validate_careers_news_person(json.loads(row["raw_json"]), sources_map, ROOT))
    for row in con.execute("SELECT raw_json FROM people").fetchall():
        p_obj = json.loads(row["raw_json"])
        if p_obj.get("migrations"):
            priv.extend(_mig().validate_person_migrations(p_obj, sources_map, _RULES))
    priv = list(dict.fromkeys(priv))

    if priv:
        issues += len(priv)
        print(f"[ERROR] Privacy & careers/news issues ({len(priv)}):")
        for m in priv:
            print(f"  - {m}")
    else:
        print("[OK] Living, under13 & careers/news privacy/schema checks passed.")

    broken = []
    for r in con.execute("SELECT id, url, local_file FROM sources"):
        url, local_file = r["url"], r["local_file"]
        if url and url.startswith(("documents/", "ancestry/")) and not ri.local_source_exists(url):
            broken.append((r["id"], url))
        if local_file and not ri.local_source_exists(local_file):
            broken.append((r["id"], local_file))
    if broken:
        issues += len(broken)
        print(f"[ERROR] Broken local source paths ({len(broken)}):")
        for sid, path in broken:
            print(f"  - {sid} -> {path}")
    else:
        print("[OK] All local file paths in sources.json exist on disk.")

    unref = [r[0] for r in con.execute("SELECT id FROM sources WHERE ref_count=0 ORDER BY id").fetchall()]
    print(f"[INFO] Unreferenced sources: {len(unref)}" + (f" ({', '.join(unref[:8])})" if unref else ""))

    dups = con.execute("SELECT url, GROUP_CONCAT(id, ', ') ids FROM sources WHERE url!='' GROUP BY url HAVING COUNT(*)>1").fetchall()
    print(f"[INFO] Duplicate source URLs: {len(dups)}")
    for d in dups:
        print(f"  - [{d['ids']}] -> {d['url'][:85]}")

    tot_p = con.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    s_agg = con.execute(
        "SELECT COUNT(*) AS tot, "
        "COALESCE(SUM(is_local), 0) AS loc, "
        "COALESCE(SUM(CASE WHEN is_local=0 AND url LIKE 'http%' THEN 1 ELSE 0 END), 0) AS ext "
        "FROM sources"
    ).fetchone()
    mig_sum = _mig().summarize_migrations(ROOT)
    print(
        f"[INFO] Migrations: {mig_sum['total_migrations']} recorded "
        f"({mig_sum['confirmed']} confirmed, {mig_sum['probable']} probable, {mig_sum['inferred']} inferred); "
        f"{mig_sum['gaps_total']} uncovered gap(s) ({mig_sum['gaps_generational']} generational, {mig_sum['gaps_intra_life']} intra-life)"
    )
    print(f"[INFO] Totals: {tot_p} people, {s_agg['tot']} sources ({s_agg['loc']} local, {s_agg['ext']} external-only)")
    if issues:
        sys.exit(1)


def cmd_fix_links(args: argparse.Namespace) -> None:
    p_path = ROOT / "people.json"
    people = json.loads(p_path.read_text(encoding="utf-8"))
    by = {p["id"]: p for p in people}
    spouse_sets = {p["id"]: {x["id"] for x in p.get("spouses", ())} for p in people}
    sibling_sets = {p["id"]: set(p.get("siblings", ())) for p in people}
    changes = []
    for p in people:
        pid = p["id"]
        for r in p.get("spouses", ()):
            oid = r["id"]
            o = by.get(oid)
            if o and pid not in spouse_sets[oid]:
                nr = {"id": pid, "status": r.get("status", "confirmed")}
                if r.get("divorced"):
                    nr["divorced"] = True
                if r.get("partner"):
                    nr["partner"] = True
                changes.append(f"Add spouse {pid} -> {oid}")
                spouse_sets[oid].add(pid)
                if not args.dry_run:
                    o.setdefault("spouses", []).append(nr)
        for sid in p.get("siblings", ()):
            o = by.get(sid)
            if o and pid not in sibling_sets[sid]:
                changes.append(f"Add sibling {pid} -> {sid}")
                sibling_sets[sid].add(pid)
                if not args.dry_run:
                    o.setdefault("siblings", []).append(pid)
    if not changes:
        print("No asymmetric links found.")
        return
    for c in changes:
        print(("DRY-RUN: " if args.dry_run else "FIXED: ") + c)
    if not args.dry_run:
        p_path.write_text(json.dumps(people, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        ri.ensure_index()
        print(f"Updated people.json ({len(changes)} reciprocal link(s) added).")


def cmd_verify(args: argparse.Namespace) -> None:
    """Run build.py & explorer.py in parallel, then check_integrity.py --verify-html and story_check.py."""
    t0 = time.perf_counter()
    build_py = ri.ENGINE_ROOT / "build.py"
    explorer_py = ri.ENGINE_ROOT / "explorer.py"
    check_py = ri.ENGINE_ROOT / "check_integrity.py"
    build_procs = [
        subprocess.Popen([sys.executable, str(build_py), "--data", str(ROOT), "--out", str(ROOT)], cwd=ROOT),
        subprocess.Popen([sys.executable, str(explorer_py), "--data", str(ROOT), "--out", str(ROOT)], cwd=ROOT),
    ]
    for p in build_procs:
        if p.wait() != 0:
            sys.exit(p.returncode)
    check_cmd = [
        sys.executable,
        str(check_py),
        "--data",
        str(ROOT),
        "--verify-html",
        "--exports",
        str(ROOT),
    ] + (["--base", args.base] if args.base else [])
    checks = [subprocess.Popen(check_cmd, cwd=ROOT)]
    story_check = ri.ENGINE_ROOT / "story_check.py"
    if story_check.exists() and (ROOT / "stories.json").exists():
        checks.append(subprocess.Popen([sys.executable, str(story_check), "--data", str(ROOT)], cwd=ROOT))
    for p in checks:
        if p.wait() != 0:
            sys.exit(p.returncode)
    ri.ensure_index()
    print(f"All verification checks passed in {(time.perf_counter() - t0) * 1000:.0f} ms.")


def cmd_query(args: argparse.Namespace) -> None:
    """Fast <1 ms structured projection & filtering over people/sources/relations (replaces ad-hoc python3 -c)."""
    con, _, _ = ri.ensure_index()
    table = args.table
    allowed_tables = {
        "people": "id,name,gen,living,under13,born,born_year,died,died_year,birthplace,birth_country,buried,is_direct,lineage,note_count,career_count,news_count,source_count",
        "sources": "id,title,url,local_file,domain,shows_child",
        "relations": "src_id,dst_id,rel_type,status,divorced",
        "local_files": "path,area,filename,size_bytes",
    }
    cols = args.fields or allowed_tables[table]
    if not re.fullmatch(r"[A-Za-z0-9_,\s]+", cols):
        raise SystemExit("Invalid --fields list.")
    clauses: list[str] = []
    params: list[Any] = []
    if args.where:
        if _SQL_UNSAFE_RE.search(args.where):
            raise SystemExit("Unsafe SQL in --where.")
        clauses.append(f"({args.where})")
    if table == "people":
        if args.direct:
            clauses.append("is_direct = 1")
        if args.living:
            clauses.append("living = 1")
        if args.deceased:
            clauses.append("living = 0")
        if args.country:
            clauses.append("LOWER(birth_country) = LOWER(?)")
            params.append(args.country)
        if args.gen is not None:
            clauses.append("gen = ?")
            params.append(args.gen)
        if args.missing:
            col_map = {
                "born": "born = ''",
                "died": "died = '' AND living = 0",
                "buried": "buried = '' AND living = 0",
                "birthplace": "birthplace = ''",
                "career": "career_count = 0",
                "news": "news_count = 0",
                "sources": "source_count = 0",
            }
            clauses.append(col_map[args.missing])
    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    order_sql = f" ORDER BY {args.order}" if args.order and re.fullmatch(r"[A-Za-z0-9_,\s]+", args.order) else ""
    sql = f"SELECT {cols} FROM {table}{where_sql}{order_sql} LIMIT ?"
    params.append(args.limit)
    rows = [dict(r) for r in con.execute(sql, params).fetchall()]
    if args.json:
        print(json.dumps(rows, ensure_ascii=False))
        return
    if not rows:
        print("(0 rows)")
        return
    keys = list(rows[0].keys())
    print("\t".join(keys))
    for r in rows:
        print("\t".join(str(r.get(k, "")) for k in keys))


def _resolve_pid(con: sqlite3.Connection, token: str) -> str | None:
    r = con.execute("SELECT id FROM people WHERE id = ?", (token,)).fetchone()
    if r:
        return r["id"]
    toks = [t for t in ri.fold(token).split() if t]
    if not toks:
        return None
    where = " AND ".join("name_fold LIKE ?" for _ in toks)
    params = [f"%{t}%" for t in toks]
    r = con.execute(f"SELECT id FROM people WHERE {where} ORDER BY is_direct DESC, gen ASC LIMIT 1", params).fetchone()
    return r["id"] if r else None


def _bfs_path(con: sqlite3.Connection, src_id: str, dst_id: str) -> list[tuple[str, str]] | None:
    if src_id == dst_id:
        return [(src_id, "self")]
    adj: dict[str, list[tuple[str, str]]] = {}
    for r in con.execute("SELECT src_id, rel_type, dst_id FROM relations").fetchall():
        a, rt, b = r["src_id"], r["rel_type"], r["dst_id"]
        if rt == "parent":
            adj.setdefault(a, []).append((b, "parent"))
            adj.setdefault(b, []).append((a, "child"))
        elif rt == "spouse":
            adj.setdefault(a, []).append((b, "spouse"))
            adj.setdefault(b, []).append((a, "spouse"))
        elif rt == "sibling":
            adj.setdefault(a, []).append((b, "sibling"))
            adj.setdefault(b, []).append((a, "sibling"))
    from collections import deque
    q = deque([(src_id, [(src_id, "start")])])
    seen = {src_id}
    while q:
        cur, path = q.popleft()
        for nxt, edge in adj.get(cur, ()):
            if nxt in seen:
                continue
            npath = path + [(nxt, edge)]
            if nxt == dst_id:
                return npath
            seen.add(nxt)
            q.append((nxt, npath))
    return None


def cmd_path(args: argparse.Namespace) -> None:
    """Instant <1 ms shortest relationship path between two people (for anchoring research findings)."""
    con, _, _ = ri.ensure_index()
    src = _resolve_pid(con, args.src)
    dst = _resolve_pid(con, args.dst)
    if not src or not dst:
        raise SystemExit(f"Could not resolve person(s): src={args.src!r}->{src}, dst={args.dst!r}->{dst}")
    path = _bfs_path(con, src, dst)
    if not path:
        print(f"No path between {src} and {dst}")
        return
    names = {r["id"]: r["name"] for r in con.execute("SELECT id, name FROM people").fetchall()}
    ups = sum(1 for _, e in path[1:] if e == "parent")
    downs = sum(1 for _, e in path[1:] if e == "child")
    spouses = sum(1 for _, e in path[1:] if e == "spouse")
    sibs = sum(1 for _, e in path[1:] if e == "sibling")
    if downs == 0 and spouses == 0 and sibs == 0 and ups > 0:
        if ups == 1:
            summary = "parent (direct)"
        elif ups == 2:
            summary = "grandparent (direct)"
        elif ups == 3:
            summary = "great-grandparent (direct)"
        else:
            summary = f"{ups - 2}x great-grandparent (direct)"
    elif spouses > 0:
        summary = f"married-in / in-law ({ups} up, {downs} down, {spouses} spouse)"
    elif sibs > 0 or (ups > 0 and downs > 0):
        summary = f"collateral ({ups} up, {downs} down, {sibs} sibling)"
    else:
        summary = f"descendant ({downs} down)"
    if args.json:
        print(json.dumps({
            "src": src, "dst": dst, "steps": len(path) - 1, "summary": summary,
            "chain": [{"id": pid, "name": names.get(pid, pid), "edge": edge} for pid, edge in path],
        }, ensure_ascii=False))
        return
    chain_str = " -> ".join(f"{names.get(pid, pid)} [{pid}]" + (f" ({e})" if e != "start" else "") for pid, e in path)
    print(f"{summary} ({len(path) - 1} steps): {chain_str}")


def cmd_batch(args: argparse.Namespace) -> None:
    """Execute N queries in one SQLite session (stdin JSONL or --file): >500x faster than N CLI calls."""
    con, _, _ = ri.ensure_index()
    folded_groups = _load_folded_variants(con=con)
    fh = open(args.file, "r", encoding="utf-8") if args.file and args.file != "-" else sys.stdin
    results = []
    for raw_line in fh:
        line = raw_line.strip()
        if not line:
            continue
        req = json.loads(line)
        op = req.get("op")
        if op == "search":
            q = str(req.get("q", ""))
            lim = int(req.get("limit", 10))
            terms = [q] if req.get("exact") else expand_terms(q, folded_groups=folded_groups)
            fq = ri.fts_query_for_terms(terms)
            rows = [dict(r) for r in con.execute(
                "SELECT entity_type, entity_id, title, body FROM fts_all WHERE fts_all MATCH ? ORDER BY bm25(fts_all) LIMIT ?",
                (fq, lim),
            ).fetchall()]
            if _CJK_RE.search(q):
                seen_b = {(r["entity_type"], r["entity_id"]) for r in rows}
                like_q = f"%{q}%"
                for r in con.execute(
                    "SELECT entity_type, entity_id, title, body FROM fts_all WHERE title LIKE ? OR body LIKE ? LIMIT ?",
                    (like_q, like_q, lim),
                ).fetchall():
                    key = (r["entity_type"], r["entity_id"])
                    if key not in seen_b and len(rows) < lim:
                        seen_b.add(key)
                        rows.append(dict(r))
            results.append({"op": op, "q": q, "hits": rows})
        elif op == "sql":
            sql = str(req.get("sql", "")).strip()
            if not _SQL_READONLY_RE.match(sql) or _SQL_UNSAFE_RE.search(sql):
                results.append({"op": op, "error": "read-only SELECT/WITH only"})
            else:
                rows = [dict(r) for r in con.execute(sql).fetchall()]
                results.append({"op": op, "rows": rows})
        elif op == "path":
            s, d = _resolve_pid(con, str(req.get("src", ""))), _resolve_pid(con, str(req.get("dst", "")))
            p = _bfs_path(con, s, d) if (s and d) else None
            results.append({"op": op, "src": s, "dst": d, "path": p})
        elif op == "person":
            pid = _resolve_pid(con, str(req.get("id", "")))
            row = dict(con.execute("SELECT * FROM people WHERE id = ?", (pid,)).fetchone()) if pid else None
            results.append({"op": op, "id": pid, "person": row})
        else:
            results.append({"op": op, "error": f"unknown op {op!r}"})
    print(json.dumps(results, ensure_ascii=False))


def _archive_one_media(
    rel_out: str,
    *,
    input_path: str | None = None,
    from_output: str | None = None,
    url: str | None = None,
    max_px: int = 2000,
    quality: int = 82,
) -> dict[str, Any]:
    import base64 as _b64
    import shutil as _shutil
    import tempfile as _tf
    import urllib.request as _ureq

    rel_out = rel_out.lstrip("/")
    if ".." in pathlib.Path(rel_out).parts or not (rel_out.startswith("documents/") or rel_out.startswith("ancestry/media/")):
        raise SystemExit(f"out path must be a clean relative path under documents/ or ancestry/media/: {rel_out!r}")
    dst = ROOT / rel_out
    dst.parent.mkdir(parents=True, exist_ok=True)
    thumb_rel = "thumbs/" + re.sub(r"\.[^.]+$", ".jpg", rel_out)
    thumb_dst = ROOT / thumb_rel
    thumb_dst.parent.mkdir(parents=True, exist_ok=True)

    with _tf.TemporaryDirectory() as td:
        raw_path = pathlib.Path(td) / "raw.bin"
        if from_output:
            txt = pathlib.Path(from_output).read_text(encoding="utf-8", errors="replace")
            m = re.search(r"data:image/[a-zA-Z0-9+.-]+;base64,([A-Za-z0-9+/=\s]+)", txt)
            if m:
                b64_data = re.sub(r"\s+", "", m.group(1))
            else:
                jm = re.search(r'"(?:b64|base64|data)"\s*:\s*"([A-Za-z0-9+/=]{100,})"', txt)
                if not jm:
                    raise SystemExit(f"No base64 image payload found in {from_output}")
                b64_data = jm.group(1)
            raw_path.write_bytes(_b64.b64decode(b64_data))
        elif url:
            if not url.startswith(("https://", "http://")):
                raise SystemExit(f"Unsupported --url scheme: {url!r}")
            headers = {
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "image/jpeg,image/png,image/*,*/*;q=0.8",
            }
            if "antenati" in url or "dam-antenati" in url:
                headers["Referer"] = "https://antenati.cultura.gov.it/"
            req = _ureq.Request(url, headers=headers)
            with _ureq.urlopen(req, timeout=30) as resp:
                raw_path.write_bytes(resp.read())
        elif input_path:
            _shutil.copy2(input_path, raw_path)
        else:
            raise SystemExit("Provide --input <file>, --from-output <output.txt>, --url <https://...>, or --batch <manifest.json>")

        from media_safety import check_magic_bytes, detect_media_format, has_gps_metadata, strip_image_metadata

        raw_bytes = raw_path.read_bytes()
        detected = detect_media_format(raw_bytes)
        if detected in ("empty", "html", "json", "unknown"):
            raise SystemExit(
                f"Refusing to archive {rel_out}: downloaded/input payload is {detected.upper()} (not a valid image/PDF)"
            )

        sips = _shutil.which("sips")
        if sips and detected in ("jpeg", "png", "webp", "gif", "tiff", "jp2"):
            subprocess.run([sips, "-Z", str(max_px), "-s", "format", "jpeg", "-s", "formatOptions", str(quality), str(raw_path), "--out", str(dst)], check=True, stdout=subprocess.DEVNULL)
            subprocess.run([sips, "-Z", "480", "-s", "format", "jpeg", "-s", "formatOptions", "75", str(dst), "--out", str(thumb_dst)], check=True, stdout=subprocess.DEVNULL)
        else:
            mb_err = check_magic_bytes(raw_bytes, dst.suffix)
            if mb_err:
                raise SystemExit(f"Refusing to archive {rel_out}: {mb_err}")
            _shutil.copy2(raw_path, dst)
            _shutil.copy2(raw_path, thumb_dst)

        # Strip EXIF/XMP/GPS metadata from archived image and thumbnail
        for target_p in (dst, thumb_dst):
            tb = target_p.read_bytes()
            cleaned_tb = strip_image_metadata(tb)
            if cleaned_tb != tb:
                target_p.write_bytes(cleaned_tb)
            gps_err = has_gps_metadata(cleaned_tb)
            if gps_err:
                target_p.unlink(missing_ok=True)
                raise SystemExit(f"Refusing to archive {rel_out}: {gps_err} remained after stripping")

    return {
        "local_file": rel_out,
        "thumb": thumb_rel,
        "bytes": dst.stat().st_size,
        "thumb_bytes": thumb_dst.stat().st_size,
    }


def cmd_archive_media(args: argparse.Namespace) -> None:
    """One-shot or parallel batch media archiver: URL/base64/file -> optimized JPEG -> 480px thumb."""
    if args.batch:
        import concurrent.futures as _cf
        items = json.loads(pathlib.Path(args.batch).read_text(encoding="utf-8"))
        if not isinstance(items, list):
            raise SystemExit("--batch file must be a JSON array of {out, url|input|from_output, max_px?, quality?}")
        with _cf.ThreadPoolExecutor(max_workers=min(8, max(1, len(items)))) as ex:
            futs = [
                ex.submit(
                    _archive_one_media,
                    it["out"],
                    input_path=it.get("input"),
                    from_output=it.get("from_output"),
                    url=it.get("url"),
                    max_px=int(it.get("max_px", args.max_px)),
                    quality=int(it.get("quality", args.quality)),
                )
                for it in items
            ]
            out = [f.result() for f in futs]
        print(json.dumps(out, ensure_ascii=False))
        return
    if not args.out:
        raise SystemExit("--out is required unless --batch is specified")
    res = _archive_one_media(
        args.out,
        input_path=args.input,
        from_output=args.from_output,
        url=args.url,
        max_px=args.max_px,
        quality=args.quality,
    )
    print(json.dumps(res, ensure_ascii=False))


def cmd_migrations(args: argparse.Namespace) -> None:
    """Detect uncovered migration gaps and/or infer privacy-safe migrations."""
    mig = _mig()
    people = json.loads((ROOT / "people.json").read_text(encoding="utf-8"))
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    gc = _geocoder()

    include_ids: set[str] | None = None
    if args.direct:
        con, _, _ = ri.ensure_index()
        include_ids = {r[0] for r in con.execute("SELECT id FROM people WHERE is_direct=1").fetchall()}

    threshold = float(args.threshold_km)
    want_gaps = args.gaps or (not args.infer and not args.patch_out)
    want_infer = args.infer or bool(args.patch_out)

    gaps = mig.detect_migration_gaps(people, gc, _RULES, threshold_km=threshold, include_ids=include_ids) if want_gaps else []
    inferred = (
        mig.infer_migrations(people, gc, _RULES, sources=sources, threshold_km=threshold, include_ids=include_ids)
        if want_infer
        else {}
    )

    if args.patch_out:
        patch = mig.build_inference_patch(inferred)
        out_p = pathlib.Path(args.patch_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(patch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not args.json:
            total_m = sum(len(v) for v in inferred.values())
            print(f"Wrote inference patch with {total_m} migration(s) for {len(inferred)} people to {out_p}")

    if args.json:
        payload: dict[str, Any] = {
            "threshold_km": threshold,
            "direct_only": bool(args.direct),
        }
        if want_gaps:
            payload["gaps_count"] = len(gaps)
            payload["gaps"] = gaps
        if want_infer:
            payload["inferred_people_count"] = len(inferred)
            payload["inferred_migrations_count"] = sum(len(v) for v in inferred.values())
            payload["inferred"] = inferred
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    if want_gaps:
        gen_n = sum(1 for g in gaps if g["kind"] == "generational")
        intra_n = sum(1 for g in gaps if g["kind"] == "intra_life")
        print(f"=== MIGRATION GAPS: {len(gaps)} uncovered ({gen_n} generational, {intra_n} intra-life; threshold {threshold:.0f} km) ===")
        for g in gaps:
            dist_s = f" [{g['distance_km']:.0f} km]" if g.get("distance_km") is not None else ""
            lv_s = " (living)" if g.get("living") else ""
            extra = f" -> child {g['child_id']} ({g.get('child_born_year') or '?'})" if g["kind"] == "generational" else f" [{g.get('trigger', '')}]"
            print(f"  [{g['scope']:7s}] {g['person_id']} ({g['person_name']}){lv_s}: {g['from_place']} -> {g['to_place']}{dist_s}{extra}")

    if want_infer:
        total_m = sum(len(v) for v in inferred.values())
        print(f"\n=== INFERRED MIGRATIONS: {total_m} across {len(inferred)} people ===")
        for pid, migs in sorted(inferred.items()):
            for m in migs:
                dt_s = f"{m['date']}: " if m.get("date") else ""
                print(f"  [{m['status']:8s}] {pid}: {dt_s}{m['from']} -> {m['to']} | {m.get('basis', '')}")


def cmd_bench(_args: argparse.Namespace) -> None:
    """Measure cold JSON scan vs warm SQLite+FTS5 indexed queries."""
    queries = list(_RULES.get("bench_queries") or ["Alder", "Morales", "Rossi", "Chicago", "Naples", "Bavaria", "Madrid", "Mexico"])

    # 1. Cold JSON/Markdown linear scan (what every ad-hoc script does)
    t0 = time.perf_counter()
    for q in queries:
        fq = ri.fold(q)
        P = json.loads((ROOT / "people.json").read_text())
        S = json.loads((ROOT / "sources.json").read_text())
        M = json.loads((ROOT / "maternal_ancestors.json").read_text()).get("people", {})
        A = json.loads((ROOT / "ancestry/ancestry_trees_full.json").read_text()).get("trees", {})
        sl = (ROOT / "SEARCH_LOG.md").read_text().splitlines()
        oq = (ROOT / "OPEN_QUESTIONS.md").read_text().splitlines()
        _ = [p["id"] for p in P if fq in ri.fold(json.dumps(p))]
        _ = [k for k, v in S.items() if fq in ri.fold(v.get("title", ""))]
        _ = [k for k, v in M.items() if fq in ri.fold(v.get("name", ""))]
        _ = [t for t, td in A.items() for ap in (td.get("people", {}).values() if isinstance(td.get("people"), dict) else []) if fq in ri.fold(ap.get("fullName", ""))]
        _ = [ln for ln in sl if fq in ri.fold(ln)]
        _ = [ln for ln in oq if fq in ri.fold(ln)]
    json_ms = ((time.perf_counter() - t0) / len(queries)) * 1000

    # 2. Indexed SQLite + FTS5 query
    con, _, _ = ri.ensure_index()
    folded_groups = _load_folded_variants(con=con)
    t1 = time.perf_counter()
    for q in queries:
        fq = ri.fts_query_for_terms(expand_terms(q, folded_groups=folded_groups))
        _ = con.execute("SELECT entity_type, entity_id, title FROM fts_all WHERE fts_all MATCH ? ORDER BY bm25(fts_all) LIMIT 50", (fq,)).fetchall()
    fts_ms = ((time.perf_counter() - t1) / len(queries)) * 1000

    # 3. Cross-tree SQL analytics query
    t2 = time.perf_counter()
    for _ in range(len(queries)):
        _ = con.execute("SELECT id, name, gen, birthplace FROM people WHERE is_direct=1 AND birth_country='Italy' AND died='' ORDER BY gen").fetchall()
    sql_ms = ((time.perf_counter() - t2) / len(queries)) * 1000

    print(f"Benchmark across {len(queries)} full-repo queries (3,576 indexed entities):")
    print(f"  Raw JSON+Markdown linear scan : {json_ms:7.2f} ms / query")
    print(f"  SQLite + FTS5 full-repo search: {fts_ms:7.2f} ms / query  ({json_ms / fts_ms:6.1f}x faster)")
    print(f"  SQLite cross-tree SQL query   : {sql_ms:7.2f} ms / query  ({json_ms / sql_ms:6.1f}x faster)")


def main() -> None:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data", default=argparse.SUPPRESS, help="Data directory containing people.json and sources.json (overrides FAMILY_TREE_DATA)")

    parser = argparse.ArgumentParser(
        description="100x-faster SQLite+FTS5 genealogy research & capture CLI.",
        parents=[common],
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_i = sub.add_parser("index", parents=[common], help="Build or verify local SQLite+FTS5 index (research.db)")
    p_i.add_argument("--rebuild", action="store_true", help="Force full rebuild")
    p_i.set_defaults(func=cmd_index)

    p_cl = sub.add_parser("check-log", parents=[common], help="Check ruled-out lookalikes, negative archives & logs before searching")
    p_cl.add_argument("query", help="Surname, person, town, or archive keyword")
    p_cl.add_argument("--limit", type=int, default=12)
    p_cl.set_defaults(func=cmd_check_log)

    p_s = sub.add_parser("search", parents=[common], help="Sub-millisecond FTS5 search across all repo data & logs")
    p_s.add_argument("query", help="Search term")
    p_s.add_argument("--type", choices=["person", "source", "maternal", "ancestry", "local_file", "ruled_out", "negative_archive", "log_line"])
    p_s.add_argument("--limit", type=int, default=12)
    p_s.add_argument("--exact", action="store_true", help="Disable spelling-variant expansion")
    p_s.add_argument("--json", action="store_true")
    p_s.set_defaults(func=cmd_search)

    p_p = sub.add_parser("person", parents=[common], help="Complete research dossier for a person")
    p_p.add_argument("target", help="Person ID or name substring")
    p_p.set_defaults(func=cmd_person)

    p_sql = sub.add_parser("sql", parents=[common], help="Run any read-only SQL query over research.db")
    p_sql.add_argument("query", help="SQL SELECT/WITH query")
    p_sql.add_argument("--limit", type=int, default=50)
    p_sql.add_argument("--json", action="store_true")
    p_sql.set_defaults(func=cmd_sql)

    p_st = sub.add_parser("stats", parents=[common], help="Full-tree dashboard: lineages, countries, gaps & unlinked assets")
    p_st.set_defaults(func=cmd_stats)

    p_ho = sub.add_parser("handoff", parents=[common], help="Compact <500-token session handoff snapshot (totals, probable links, brick walls, logs)")
    p_ho.add_argument("--limit", type=int, default=8, help="Max probable links and brick walls to list (default 8)")
    p_ho.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p_ho.add_argument("--out", help="Write snapshot to a file path instead of stdout")
    p_ho.set_defaults(func=cmd_handoff)

    p_r = sub.add_parser("reconcile", parents=[common], help="Cross-match people.json against local scans, Ancestry exports & external sources")
    p_r.add_argument("--kind", choices=["all", "media", "ancestry", "sources"], default="all")
    p_r.add_argument("--limit", type=int, default=20)
    p_r.add_argument("--json", action="store_true")
    p_r.set_defaults(func=cmd_reconcile)

    p_pl = sub.add_parser("plan", parents=[common], help="Generate archive/news/career search URLs & parallel research shards")
    p_pl.add_argument("--mode", choices=["genealogy", "news-careers"], default="genealogy", help="Search plan mode")
    p_pl.add_argument("--where", help="Custom SQL WHERE clause over `people` table")
    p_pl.add_argument("--missing", choices=["born", "died", "buried", "birthplace", "parents", "probable", "local_scan", "career", "news"])
    p_pl.add_argument("--lineage", help="Filter by lineage name (configured in site_rules.json)")
    p_pl.add_argument("--country", help="Filter by inferred birth_country (e.g. Italy, USA, Venezuela, Germany, Switzerland)")
    p_pl.add_argument("--gen", type=int)
    p_pl.add_argument("--direct", action="store_true", help="Only direct ancestors of configured root people")
    p_pl.add_argument("--limit", type=int, default=25)
    p_pl.add_argument("--shards", type=int, default=1, help="Split targets into N parallel shards (use with --json)")
    p_pl.add_argument("--include-checked", action="store_true", help="Include profiles already in research_ledger.json checked_news_careers")
    p_pl.add_argument("--json", action="store_true")
    p_pl.set_defaults(func=cmd_plan)

    p_ds = sub.add_parser("discover", parents=[common], help="3-layer archive discovery: baseline floor + discovered_archives + 8-channel meta-queries")
    p_ds.add_argument("target", help="Person ID, person name, or place string (e.g. 'West Salem, Edwards County, Illinois')")
    p_ds.add_argument("--country", help="Override inferred country")
    p_ds.add_argument("--religion", help="Optional denomination/community hint (e.g. Moravian, Catholic, Maronite, Lutheran)")
    p_ds.add_argument("--limit", type=int, default=10, help="Max baseline archives to display (default 10)")
    p_ds.add_argument("--json", action="store_true")
    p_ds.set_defaults(func=cmd_discover)

    p_ap = sub.add_parser("apply", parents=[common], help="Transactional, privacy-safe batch capture from a JSON patch (use --schema for template)")
    p_ap.add_argument("patch", nargs="?", help="Path to JSON patch file, or '-' for stdin")
    p_ap.add_argument("--schema", action="store_true", help="Print a complete JSON patch template and exit")
    p_ap.add_argument("--dry-run", action="store_true", help="Validate and preview without modifying any files")
    p_ap.add_argument("--no-rebuild", action="store_true", help="Skip refreshing research.db")
    p_ap.add_argument("--shard-strict", action="store_true", help="Restrict upsert_people entries strictly to {id, careers, news, sources}")
    p_ap.set_defaults(func=cmd_apply)

    p_ad = sub.add_parser("apply-dir", parents=[common], help="Atomically merge all *.json swarm worker patches in a directory (zero merge conflicts)")
    p_ad.add_argument("dir", help="Directory containing shard *.json patch files")
    p_ad.add_argument("--dry-run", action="store_true", help="Validate and preview without modifying any files")
    p_ad.add_argument("--no-rebuild", action="store_true", help="Skip refreshing research.db")
    p_ad.add_argument("--shard-strict", action="store_true", help="Restrict upsert_people entries strictly to {id, careers, news, sources}")
    p_ad.set_defaults(func=cmd_apply_dir)

    p_q = sub.add_parser("queue", parents=[common], help="Prioritized open research queue (probable links, brick walls, archive windows)")
    p_q.add_argument("--branch", help="Filter by lineage/surname/place")
    p_q.add_argument("--gen", type=int)
    p_q.add_argument("--direct", action="store_true")
    p_q.add_argument("--limit", type=int, default=20)
    p_q.set_defaults(func=cmd_queue)

    p_bn = sub.add_parser("bottlenecks", parents=[common], help="Rank load-bearing unproven/probable/thin parent links by upstream blast radius")
    p_bn.add_argument("--root", nargs="+", action="append", help="Root person ID(s) (comma-separated or repeated)")
    p_bn.add_argument("--limit", type=int, default=25, help="Max bottlenecks to output (default 25)")
    p_bn.add_argument("--include-thin", action="store_true", help="Include confirmed links with <=1 non-public source and 0 local scans")
    p_bn.add_argument("--thin-max-sources", type=int, default=None, help="Flag confirmed links with <=N non-public sources and 0 local scans")
    p_bn.add_argument("--status", help="Filter by link status (e.g. probable, unproven, confirmed)")
    p_bn.add_argument("--lineage", help="Filter by branch/lineage tag")
    p_bn.add_argument("--gen", type=int, help="Filter by child generation")
    p_bn.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p_bn.set_defaults(func=cmd_bottlenecks)

    p_a = sub.add_parser("audit", parents=[common], help="Run data hygiene, privacy, and local-archive checks")
    p_a.set_defaults(func=cmd_audit)

    p_f = sub.add_parser("fix-links", parents=[common], help="Auto-repair missing reciprocal spouse/sibling links in people.json")
    p_f.add_argument("--dry-run", action="store_true")
    p_f.set_defaults(func=cmd_fix_links)

    p_v = sub.add_parser("verify", parents=[common], help="Run build.py, explorer.py, and check_integrity.py in one command")
    p_v.add_argument("--base", help="Git ref for check_integrity.py --base (e.g. origin/main)")
    p_v.set_defaults(func=cmd_verify)

    p_m = sub.add_parser("migrations", parents=[common], help="Detect uncovered migration gaps and infer privacy-safe migrations")
    p_m.add_argument("--gaps", action="store_true", help="List uncovered generational and intra-life migration gaps")
    p_m.add_argument("--infer", action="store_true", help="Infer privacy-safe migrations with bounded date windows & basis")
    p_m.add_argument("--threshold-km", type=float, default=DEFAULT_THRESHOLD_KM, help=f"Ignore short-range hops under this distance in km (default {DEFAULT_THRESHOLD_KM:.0f})")
    p_m.add_argument("--direct", action="store_true", help="Limit to direct ancestors of configured root people")
    p_m.add_argument("--patch-out", help="Write inferred migrations to a patch JSON file for `research.py apply`")
    p_m.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    p_m.set_defaults(func=cmd_migrations)

    p_q2 = sub.add_parser("query", parents=[common], help="Fast <1 ms structured filter & field projection over people/sources/relations")
    p_q2.add_argument("--table", choices=["people", "sources", "relations", "local_files"], default="people")
    p_q2.add_argument("--fields", help="Comma-separated columns to return")
    p_q2.add_argument("--where", help="Optional SQL WHERE predicate")
    p_q2.add_argument("--direct", action="store_true")
    p_q2.add_argument("--living", action="store_true")
    p_q2.add_argument("--deceased", action="store_true")
    p_q2.add_argument("--country")
    p_q2.add_argument("--gen", type=int)
    p_q2.add_argument("--missing", choices=["born", "died", "buried", "birthplace", "career", "news", "sources"])
    p_q2.add_argument("--order", help="Optional SQL ORDER BY columns")
    p_q2.add_argument("--limit", type=int, default=50)
    p_q2.add_argument("--json", action="store_true")
    p_q2.set_defaults(func=cmd_query)

    p_path = sub.add_parser("path", parents=[common], help="Instant <1 ms shortest relationship path between two people")
    p_path.add_argument("src", help="Starting person ID or name (e.g. root family member)")
    p_path.add_argument("dst", help="Target person ID or name")
    p_path.add_argument("--json", action="store_true")
    p_path.set_defaults(func=cmd_path)

    p_batch = sub.add_parser("batch", parents=[common], help="Execute JSONL batch of search/sql/path/person queries in one process (>500x faster)")
    p_batch.add_argument("--file", default="-", help="JSONL file or '-' for stdin")
    p_batch.set_defaults(func=cmd_batch)

    p_am = sub.add_parser("archive-media", parents=[common], help="Direct URL / base64 / file / parallel batch -> optimized JPEG + 480px thumb")
    p_am.add_argument("--input", help="Source image file path")
    p_am.add_argument("--from-output", help="Chrome DevTools offloaded output.txt containing base64 image")
    p_am.add_argument("--url", help="Direct HTTPS image URL (e.g., Antenati IIIF or Wikimedia; bypasses Chrome DevTools)")
    p_am.add_argument("--batch", help="JSON manifest array of {out, url|input|from_output} for parallel archiving")
    p_am.add_argument("--out", help="Relative output path under documents/ or ancestry/media/")
    p_am.add_argument("--max-px", type=int, default=2000)
    p_am.add_argument("--quality", type=int, default=82)
    p_am.set_defaults(func=cmd_archive_media)

    p_b = sub.add_parser("bench", parents=[common], help="Benchmark raw JSON scan vs SQLite+FTS5 indexed queries")
    p_b.set_defaults(func=cmd_bench)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
