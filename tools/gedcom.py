#!/usr/bin/env python3
"""Privacy-safe GEDCOM 5.5.1 / 7.0 import and export for family-tree-engine.

Usage:
  python3 tools/gedcom.py export --data DIR --out FILE.ged [--format 7.0|5.5.1] [--omit-under13] [--no-verify-privacy]
  python3 tools/gedcom.py import FILE.ged --out DIR [--title "..."] [--living-cutoff YEAR] [--redact-living-places] [--overwrite]
"""
from __future__ import annotations

import argparse
from collections import Counter, deque
import datetime
import json
import pathlib
import re
import sys
import unicodedata
from typing import Any

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from geocoder import Geocoder, audit_birthplaces
from integrity_bio import check_bio_and_chronology, parse_genealogy_date
from integrity_html import EXACT_DOB_ES_RE, verify_gedcom_privacy
from privacy_rules import (
    CONFIDENCE_VALUES,
    MONTH_DAY_RE,
    MONTH_RE,
    NUMERIC_DOB_RE,
    US_ST,
    check_living_pii_text,
    extract_year,
    fold,
    is_child_person,
    is_fail_closed_date_ambiguous,
    is_living_privacy,
    is_private_site_source,
    living_place,
    load_site_and_rules,
    scrub_living_names_from_text,
    validate_living_career_place,
)

# ---------------------------------------------------------------------------
# Shared constants & date/name/text helpers
# ---------------------------------------------------------------------------

_GED_MONTHS = (
    "", "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
)
_ENG_MONTHS = (
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)
_MONTH_LOOKUP: dict[str, int] = {
    "jan": 1, "january": 1, "ene": 1, "enero": 1, "janvier": 1, "januar": 1, "gennaio": 1, "stycznia": 1, "januari": 1, "januarie": 1, "január": 1, "ledna": 1, "janeiro": 1, "ינואר": 1, "มกราคม": 1,
    "feb": 2, "february": 2, "febrero": 2, "février": 2, "fevrier": 2, "februar": 2, "febbraio": 2, "lutego": 2, "februari": 2, "februarie": 2, "február": 2, "února": 2, "fevereiro": 2, "פברואר": 2, "กุมภาพันธ์": 2,
    "mar": 3, "march": 3, "marzo": 3, "mars": 3, "märz": 3, "marz": 3, "marca": 3, "maart": 3, "március": 3, "března": 3, "março": 3, "marco": 3, "maret": 3, "mac": 3, "מרץ": 3, "מרס": 3, "มีนาคม": 3,
    "apr": 4, "april": 4, "abr": 4, "abril": 4, "avril": 4, "aprile": 4, "kwietnia": 4, "április": 4, "dubna": 4, "אפריל": 4, "เมษายน": 4,
    "may": 5, "mayo": 5, "mai": 5, "maggio": 5, "maja": 5, "mei": 5, "május": 5, "května": 5, "maio": 5, "מאי": 5, "พฤษภาคม": 5,
    "jun": 6, "june": 6, "junio": 6, "juin": 6, "juni": 6, "junie": 6, "giugno": 6, "czerwca": 6, "június": 6, "června": 6, "junho": 6, "יוני": 6, "มิถุนายน": 6,
    "jul": 7, "july": 7, "julio": 7, "juillet": 7, "juli": 7, "julie": 7, "luglio": 7, "lipca": 7, "július": 7, "července": 7, "julho": 7, "julai": 7, "יולי": 7, "กรกฎาคม": 7,
    "aug": 8, "august": 8, "ago": 8, "agosto": 8, "août": 8, "aout": 8, "sierpnia": 8, "augustus": 8, "augusztus": 8, "srpna": 8, "agustus": 8, "ogos": 8, "אוגוסט": 8, "สิงหาคม": 8,
    "sep": 9, "sept": 9, "september": 9, "septiembre": 9, "setiembre": 9, "septembre": 9, "settembre": 9, "września": 9, "szeptember": 9, "září": 9, "setembro": 9, "ספטמבר": 9, "กันยายน": 9,
    "oct": 10, "october": 10, "octubre": 10, "octobre": 10, "oktober": 10, "ottobre": 10, "października": 10, "október": 10, "října": 10, "outubro": 10, "אוקטובר": 10, "ตุลาคม": 10,
    "nov": 11, "november": 11, "noviembre": 11, "novembre": 11, "listopada": 11, "listopadu": 11, "novembro": 11, "nopember": 11, "נובמבר": 11, "พฤศจิกายน": 11,
    "dec": 12, "december": 12, "dic": 12, "diciembre": 12, "décembre": 12, "decembre": 12, "dezember": 12, "dicembre": 12, "grudnia": 12, "desember": 12, "disember": 12, "prosince": 12, "dezembro": 12, "דצמבר": 12, "ธันวาคม": 12,
}

_PAREN_STRIP_RE = re.compile(r"\s*\([^)]*\)")
_SUFFIX_RE = re.compile(r"^(?:Jr\.?|Sr\.?|II|III|IV|V)$", re.I)
_SURNAME_PARTICLES = frozenset({
    "de", "del", "della", "dello", "degli", "di", "da", "do", "dos", "das",
    "von", "van", "zu", "zum", "zur", "la", "le", "lo", "du", "des",
    "san", "santa", "st.", "al", "el", "bin", "ibn", "ben", "bint", "binti", "bat", "בן", "בת", "abu",
    "mac", "mc", "ap", "ab",
})
_TWO_WORD_PARTICLES = frozenset({
    ("van", "der"), ("van", "den"), ("van", "de"), ("van", "het"), ("van", "'t"),
    ("de", "la"), ("de", "los"), ("de", "las"), ("de", "lo"), ("del", "la"),
    ("de", "le"), ("da", "silva"),
})

_MON_EN_PAT = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
_YEAR_ONLY_EN_RE = re.compile(rf"\b\d{{1,2}}\s+{_MON_EN_PAT}\.?,?\s+((?:19|20)\d\d)\b", re.I)
_YEAR_ONLY_MDY_RE = re.compile(rf"\b{_MON_EN_PAT}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+((?:19|20)\d\d)\b", re.I)
_YEAR_ONLY_ES_RE = re.compile(
    r"\b\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)\s+de\s+((?:19|20)\d\d)\b",
    re.I,
)
_NUMERIC_DOB_YEAR_RE = re.compile(
    r"\b(?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])[/-]((?:19|20)\d{2})\b"
    r"|\b(?:0?[1-9]|[12]\d|3[01])\.(?:0?[1-9]|1[0-2])\.((?:19|20)\d{2})\b"
)
_ST_PAT = "|".join(re.escape(k) for k in sorted(tuple(US_ST.keys()) + ("Hawai\u02bbi", "Hawai'i"), key=len, reverse=True))
_TW_PAT = r"(?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)|St\.)(?: (?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)))*"
_CRED_PAT = r"(?:CCC-SLP|SLP|RN|LCSW|LMHC|LMSW|Ph\.?D|M\.?D|D\.?O|M\.?S|M\.?A|M\.?S\.?W|B\.?S|B\.?A|B\.?S\.?E\.?E|M\.?B\.?A|M\.?Ed|Ed\.?D|Psy\.?D|J\.?D|CPA|Esq|Jr|Sr|II|III|IV|DDS|DVM|DPT|OTR|PT|NP|PE|PA-C|FACS|FACP)"
_US_TOWN_RE = re.compile(rf"\b{_TW_PAT}(?: and {_TW_PAT})*,\s*({_ST_PAT})(?!\w)(?!\s*,\s*(?:{_CRED_PAT}|{_ST_PAT})(?!\w))")
_STATE_FORMER_RE = re.compile(r"(([A-Z][a-z]+(?: [A-Z][a-z]+)?, USA)) \(formerly \2\)")
_STATE_ALSO_RE = re.compile(r"(([A-Z][a-z]+(?: [A-Z][a-z]+)?, USA)) \(also \2, ")


_CJK_EXACT_DOB_RE = re.compile(r"(\d{4})\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日")
_WAREKI_BASE_GED = {"明治": 1867, "大正": 1911, "昭和": 1925, "平成": 1988, "令和": 2018}
_WAREKI_DOB_RE = re.compile(r"(明治|大正|昭和|平成|令和)\s*(元|\d{1,2})\s*年(?:\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?)?")
_CYR_MONTH_GED = {
    "января": 1, "январь": 1, "січня": 1, "февраля": 2, "февраль": 2, "лютого": 2,
    "марта": 3, "март": 3, "березня": 3, "апреля": 4, "апрель": 4, "квітня": 4,
    "мая": 5, "май": 5, "травня": 5, "июня": 6, "июнь": 6, "червня": 6,
    "июля": 7, "июль": 7, "липня": 7, "августа": 8, "август": 8, "серпня": 8,
    "сентября": 9, "сентябрь": 9, "вересня": 9, "октября": 10, "октябрь": 10, "жовтня": 10,
    "ноября": 11, "ноябрь": 11, "листопада": 11, "декабря": 12, "декабрь": 12, "грудня": 12,
}
_CYR_DOB_YEAR_RE = re.compile(r"\b\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря|січня|лютого|березня|квітня|травня|червня|липня|серпня|вересня|жовтня|листопада|грудня)\s+(\d{4})\b", re.I)


_MULTI_MON_PAT = "|".join(re.escape(k) for k in sorted(_MONTH_LOOKUP, key=len, reverse=True))
_YEAR_ONLY_MULTI_RE = re.compile(rf"\b\d{{1,2}}\.?\s+(?:de\s+|ב-?)?(?:{_MULTI_MON_PAT})\.?(?:\s+de)?\s+((?:19|20|2[456])\d\d)\b", re.I)
_YEAR_ONLY_HU_RE = re.compile(rf"\b((?:19|20)\d\d)\.\s*(?:{_MULTI_MON_PAT})\s+\d{{1,2}}\.", re.I)


def _scrub_year_only(text: str) -> str:
    if not text:
        return ""
    s = _YEAR_ONLY_EN_RE.sub(r"\1", text)
    s = _YEAR_ONLY_MDY_RE.sub(r"\1", s)
    s = _YEAR_ONLY_ES_RE.sub(r"\1", s)
    s = _YEAR_ONLY_HU_RE.sub(r"\1", s)
    s = _YEAR_ONLY_MULTI_RE.sub(lambda m: str(int(m.group(1)) - 543) if int(m.group(1)) >= 2400 else m.group(1), s)
    s = _NUMERIC_DOB_YEAR_RE.sub(lambda m: m.group(1) or m.group(2), s)
    s = _CYR_DOB_YEAR_RE.sub(r"\1", s)
    s = _CJK_EXACT_DOB_RE.sub(r"\1", s)
    s = _WAREKI_DOB_RE.sub(lambda m: str(_WAREKI_BASE_GED[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))), s)
    return s


def _state_only_text(text: str, rules: dict | None = None) -> str:
    if not text:
        return ""
    s = text
    for a, b in (rules or {}).get("living_place_edits", []):
        s = s.replace(a, b)
    s = _US_TOWN_RE.sub(lambda m: US_ST.get(m.group(1), "Hawaii") + ", USA", s)
    s = _STATE_FORMER_RE.sub(r"\1", s)
    s = _STATE_ALSO_RE.sub(r"\1 (", s)
    return s


def _has_exact_dob(text: str) -> bool:
    if not text:
        return False
    return bool(MONTH_DAY_RE.search(text) or NUMERIC_DOB_RE.search(text) or EXACT_DOB_ES_RE.search(text))


def _compile_word_alt_re(terms: set[str] | list[str]) -> re.Pattern[str] | None:
    cleaned = sorted({t for t in terms if t}, key=len, reverse=True)
    if not cleaned:
        return None
    return re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(t) for t in cleaned) + r")(?![A-Za-z0-9_])", re.I)


def _extract_stripped_towns(place_str: str | None, rules: dict | None) -> list[str]:
    if not place_str or "," not in place_str:
        return []
    parts = [x.strip() for x in place_str.split(",") if x.strip()]
    if len(parts) < 2 or len(parts[0]) < 3:
        return []
    stripped = living_place(place_str, rules)
    stripped_segs = {fold(seg.strip()) for seg in stripped.split(",") if seg.strip()}
    if fold(parts[0]) in stripped_segs:
        return []
    return [parts[0]]


_CJK_GED_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
_CJK3_GED = {"長谷川", "小笠原", "佐々木", "五十嵐", "久保田", "宇都宮", "佐久間", "伊集院", "大河内"}
_CJK2_GED = {"歐陽", "欧阳", "司馬", "司马", "司徒", "上官", "諸葛", "诸葛", "東方", "东方", "皇甫", "慕容", "宇文", "長孫", "长孙", "夏侯", "公孫", "公孙", "남궁", "황보", "제갈", "사공", "선우", "독고", "서문"}
_EAST_SLAVIC_PATR_RE = re.compile(r"(?:ович|евич|ич|овна|евна|ична|івна|ївна|авіч|аўна|ұлы|қызы)$", re.I)


def _split_name_parts(p: dict) -> tuple[str, str, str, bool]:
    """Return (given, surname, suffix, family_first) from a person dict."""
    raw = str(p.get("name") or "").strip().replace("\u3000", " ")
    clean = re.sub(r"\s+", " ", _PAREN_STRIP_RE.sub("", raw)).strip()
    family_first = p.get("name_order") == "family-first"
    g_ovr = p.get("given_name")
    s_ovr = p.get("surname")
    if g_ovr is not None or s_ovr is not None:
        given = str(g_ovr or "").strip()
        surname = str(s_ovr or "").strip()
        if not given and clean and surname:
            given = clean.replace(surname, "", 1).strip()
        elif not surname and clean and given:
            surname = clean.replace(given, "", 1).strip()
        if not family_first and surname and clean.startswith(surname + " ") and given:
            family_first = True
        return given or clean, surname, "", family_first

    ws = clean.split()
    if not ws:
        return "Unknown", "", "", False
    if p.get("single_name"):
        return clean, "", "", family_first
    if len(ws) == 1:
        # Spaceless CJK / Hangul name (e.g. 김구 -> ("구", "김"), 黃金山 -> ("金山", "黃"), 山田太郎 -> ("太郎", "山田"))
        w0 = ws[0]
        if len(w0) >= 2 and _CJK_GED_RE.search(w0):
            if len(w0) >= 4 and w0[:3] in _CJK3_GED:
                return w0[3:], w0[:3], "", True
            if len(w0) >= 3 and w0[:2] in _CJK2_GED:
                return w0[2:], w0[:2], "", True
            if len(w0) == 4 and not any("\uac00" <= c <= "\ud7af" for c in w0):
                return w0[2:], w0[:2], "", True
            return w0[1:], w0[0], "", True
        return w0, "", "", family_first
    if family_first or (not p.get("name_order") and _CJK_GED_RE.search(clean)):
        return " ".join(ws[1:]), ws[0], "", True
    # East Slavic / Kazakh / Azerbaijani ФИО order
    if len(ws) == 3 and _EAST_SLAVIC_PATR_RE.search(ws[2]) and not _EAST_SLAVIC_PATR_RE.search(ws[1]):
        return f"{ws[1]} {ws[2]}", ws[0], "", True
    if len(ws) == 4 and ws[3].lower() in ("oğlu", "oglu", "qızı", "qizi", "kızı", "kizi"):
        return " ".join(ws[1:]), ws[0], "", True
    # South Indian leading initials (e.g. "S. Ramanujan", "A. P. J. Abdul Kalam")
    hop = p.get("house_or_patronymic") if isinstance(p.get("house_or_patronymic"), dict) else {}
    if hop.get("type") == "initials" or (len(ws) >= 2 and re.match(r"^[A-Za-z]\.$", ws[0])):
        rest = [w for w in ws if not re.match(r"^[A-Za-z]\.$", w)]
        if len(rest) == 1:
            return rest[0], "", "", False
        if len(rest) >= 2 and (hop.get("type") == "initials" or len(ws) - len(rest) >= 2):
            return " ".join(rest[:-1]), rest[-1], "", False

    suffix = ""
    if len(ws) >= 3 and _SUFFIX_RE.match(ws[-1]):
        suffix = ws.pop()
    if len(ws) >= 4 and (ws[-3].lower(), ws[-2].lower()) in _TWO_WORD_PARTICLES:
        given = " ".join(ws[:-3])
        surname = " ".join(ws[-3:])
    elif len(ws) >= 3 and ws[-2].lower() in _SURNAME_PARTICLES:
        given = " ".join(ws[:-2])
        surname = " ".join(ws[-2:])
    else:
        given = " ".join(ws[:-1])
        surname = ws[-1]
    return given, surname, suffix, False


def _format_ged_name(given: str, surname: str, suffix: str = "", family_first: bool = False) -> str:
    if not surname:
        return given
    if family_first:
        base = f"/{surname}/ {given}".strip()
    else:
        base = f"{given} /{surname}/".strip()
    return f"{base} {suffix}".strip() if suffix else base


def _clean_other_name_where(where: str, rules: dict | None) -> str:
    w = str(where or "")
    for pat, rep in (rules or {}).get("other_name_where_regex_replacements", []):
        w = re.sub(pat, rep, w)
    exact_map = {
        k.lower(): v
        for k, v in (
            (rules or {}).get("other_name_where_exact_replacements")
            or {"family address book": "family nickname"}
        ).items()
    }
    wl = w.strip().lower()
    if wl in exact_map:
        w = exact_map[wl]
    return w.strip()


def _engine_single_to_ged(text: str) -> str:
    s = re.sub(r"\s+", " ", text.strip())
    if not s:
        return ""
    m = re.match(r"^(?:生于|生於)?\s*(\d{4})\s*年(?:\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?)?$", s)
    if m:
        y = int(m.group(1))
        if m.group(2) and m.group(3) and 1 <= int(m.group(2)) <= 12:
            return f"{int(m.group(3))} {_GED_MONTHS[int(m.group(2))]} {y}"
        if m.group(2) and 1 <= int(m.group(2)) <= 12:
            return f"{_GED_MONTHS[int(m.group(2))]} {y}"
        return str(y)
    m = _WAREKI_DOB_RE.fullmatch(s)
    if m:
        y = _WAREKI_BASE_GED[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))
        if m.group(3) and m.group(4) and 1 <= int(m.group(3)) <= 12:
            return f"{int(m.group(4))} {_GED_MONTHS[int(m.group(3))]} {y}"
        if m.group(3) and 1 <= int(m.group(3)) <= 12:
            return f"{_GED_MONTHS[int(m.group(3))]} {y}"
        return str(y)
    m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return f"{int(m.group(1))} {_GED_MONTHS[int(m.group(2))]} {m.group(3)}"
    m = re.match(r"^0?(\d{1,2})\s+([а-яёіїєґ]+)\s+(\d{4})(?:\s*г\.?)?$", s, re.I)
    if m and m.group(2).lower() in _CYR_MONTH_GED:
        return f"{int(m.group(1))} {_GED_MONTHS[_CYR_MONTH_GED[m.group(2).lower()]]} {m.group(3)}"
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12:
            return f"{d} {_GED_MONTHS[mo]} {y}"
    m = re.match(r"^(\d{4})-(\d{1,2})$", s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12:
            return f"{_GED_MONTHS[mo]} {y}"
    m = re.match(r"^(?:พ\.ศ\.|B\.?E\.?)\s*(2[456]\d{2})$", s, re.I)
    if m:
        return str(int(m.group(1)) - 543)
    m = re.match(r"^(\d{4})\.\s*([^\W\d_]+)\s+(\d{1,2})\.?$", s, re.I)
    if m and m.group(2).lower() in _MONTH_LOOKUP:
        return f"{int(m.group(3))} {_GED_MONTHS[_MONTH_LOOKUP[m.group(2).lower()]]} {m.group(1)}"
    m = re.match(r"^0?(\d{1,2})(?:st|nd|rd|th|\.)?\s+(?:de\s+|ב-?)?([^\W\d_]+)\.?(?:\s+de)?\s+(\d{4})$", s, re.I)
    if m and m.group(2).lower() in _MONTH_LOOKUP:
        y = int(m.group(3))
        if y >= 2400 and any("\u0e00" <= c <= "\u0e7f" for c in m.group(2)):
            y -= 543
        return f"{int(m.group(1))} {_GED_MONTHS[_MONTH_LOOKUP[m.group(2).lower()]]} {y}"
    m = re.match(r"^([^\W\d_]+)\.?\s+0?(\d{1,2})(?:st|nd|rd|th)?(?:,|\s)\s*(\d{4})$", s, re.I)
    if m and m.group(1).lower() in _MONTH_LOOKUP:
        return f"{int(m.group(2))} {_GED_MONTHS[_MONTH_LOOKUP[m.group(1).lower()]]} {m.group(3)}"
    m = re.match(r"^([^\W\d_]+)\.?,?(?:\s+de)?\s+(\d{4})$", s, re.I)
    if m and m.group(1).lower() in _MONTH_LOOKUP:
        return f"{_GED_MONTHS[_MONTH_LOOKUP[m.group(1).lower()]]} {m.group(2)}"
    m = re.match(r"^(\d{4})$", s)
    if m:
        y = int(m.group(1))
        return str(y - 3760) if 5000 <= y <= 5999 else m.group(1)
    return ""


def engine_date_to_gedcom(raw: str | None, *, year_only: bool = False) -> str:
    """Convert an engine date string to GEDCOM date syntax."""
    if not raw or not isinstance(raw, str):
        return ""
    s = re.sub(r"\s+", " ", raw.strip())
    if not s or s.lower() in ("unknown", "?", "n/a", "none", "living", "undated"):
        return ""
    if year_only:
        y = extract_year(s)
        return str(y) if y is not None else ""

    m_dec = re.match(r"^(\d{3}0)s$", s, re.I)
    if m_dec:
        y = int(m_dec.group(1))
        return f"BET {y} AND {y + 9}"

    m_bet = re.match(r"^(?:between|bet\.?)\s+(.+?)\s+and\s+(.+)$", s, re.I)
    if m_bet:
        lhs = _engine_single_to_ged(m_bet.group(1)) or m_bet.group(1).strip().upper()
        rhs = _engine_single_to_ged(m_bet.group(2)) or m_bet.group(2).strip().upper()
        return f"BET {lhs} AND {rhs}"

    if not re.match(r"^\d{4}-\d{1,2}(?:-\d{1,2})?$", s):
        m_rng = re.match(r"^(.+?)\s*[–—-]\s*(.+)$", s)
        if m_rng:
            lhs = _engine_single_to_ged(m_rng.group(1))
            rhs = _engine_single_to_ged(m_rng.group(2))
            if lhs and rhs:
                return f"BET {lhs} AND {rhs}"

    m_bef = re.match(r"^(?:before|bef\.?|prior\s+to)\s+(.+)$", s, re.I)
    if m_bef:
        inner = _engine_single_to_ged(m_bef.group(1))
        return f"BEF {inner}" if inner else ""

    m_aft = re.match(r"^(?:after|aft\.?|from|since)\s+(.+)$", s, re.I)
    if m_aft:
        inner = _engine_single_to_ged(m_aft.group(1))
        return f"AFT {inner}" if inner else ""

    m_abt = re.match(
        r"^(?:c\.|ca\.|circa|abt\.?|about|approx\.?|est\.?|bapt(?:ized|ised)?\.?|bap\.?|~)\s*(.+)$",
        s,
        re.I,
    )
    if m_abt:
        inner = _engine_single_to_ged(m_abt.group(1))
        return f"ABT {inner}" if inner else ""

    single = _engine_single_to_ged(s)
    if single:
        return single
    # Fallback: preserve parseable year if present
    y = extract_year(s)
    return f"ABT {y}" if (y is not None and "c." in s.lower()) else (str(y) if y is not None else "")


def _ged_single_to_eng(text: str) -> str:
    s = re.sub(r"\s+", " ", text.strip())
    if not s:
        return ""
    m = re.match(r"^0?(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$", s)
    if m and m.group(2).lower() in _MONTH_LOOKUP:
        mo = _MONTH_LOOKUP[m.group(2).lower()]
        return f"{int(m.group(1))} {_ENG_MONTHS[mo]} {m.group(3)}"
    m = re.match(r"^([A-Za-z]+)\s+(\d{4})$", s)
    if m and m.group(1).lower() in _MONTH_LOOKUP:
        mo = _MONTH_LOOKUP[m.group(1).lower()]
        return f"{_ENG_MONTHS[mo]} {m.group(2)}"
    m = re.match(r"^(\d{4})$", s)
    if m:
        return m.group(1)
    m = re.match(r"^(?:生于|生於)?\s*(\d{4})\s*年(?:\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?)?$", s)
    if m:
        y = int(m.group(1))
        if m.group(2) and m.group(3) and 1 <= int(m.group(2)) <= 12:
            return f"{int(m.group(3))} {_GED_MONTHS[int(m.group(2))]} {y}"
        if m.group(2) and 1 <= int(m.group(2)) <= 12:
            return f"{_GED_MONTHS[int(m.group(2))]} {y}"
        return str(y)
    m = _WAREKI_DOB_RE.fullmatch(s)
    if m:
        y = _WAREKI_BASE_GED[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))
        if m.group(3) and m.group(4) and 1 <= int(m.group(3)) <= 12:
            return f"{int(m.group(4))} {_GED_MONTHS[int(m.group(3))]} {y}"
        if m.group(3) and 1 <= int(m.group(3)) <= 12:
            return f"{_GED_MONTHS[int(m.group(3))]} {y}"
        return str(y)
    m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return f"{int(m.group(1))} {_GED_MONTHS[int(m.group(2))]} {m.group(3)}"
    m = re.match(r"^0?(\d{1,2})\s+([а-яёіїєґ]+)\s+(\d{4})(?:\s*г\.?)?$", s, re.I)
    if m and m.group(2).lower() in _CYR_MONTH_GED:
        return f"{int(m.group(1))} {_GED_MONTHS[_CYR_MONTH_GED[m.group(2).lower()]]} {m.group(3)}"
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        mo = int(m.group(2))
        if 1 <= mo <= 12:
            return f"{int(m.group(3))} {_ENG_MONTHS[mo]} {m.group(1)}"
    return s


def gedcom_date_to_engine(raw: str | None) -> str:
    """Normalize a GEDCOM date string to family-tree-engine date format."""
    if not raw or not isinstance(raw, str):
        return ""
    s = re.sub(r"^@#D[^@]+@\s*", "", raw.strip())
    s = re.sub(r"\s+", " ", s).strip()
    if not s:
        return ""
    m = re.match(r"^BET\s+(.+?)\s+AND\s+(.+)$", s, re.I)
    if m:
        lhs = _ged_single_to_eng(m.group(1))
        rhs = _ged_single_to_eng(m.group(2))
        return f"{lhs}–{rhs}" if (lhs and rhs) else s
    m = re.match(r"^FROM\s+(.+?)\s+TO\s+(.+)$", s, re.I)
    if m:
        lhs = _ged_single_to_eng(m.group(1))
        rhs = _ged_single_to_eng(m.group(2))
        return f"{lhs}–{rhs}" if (lhs and rhs) else s
    m = re.match(r"^(?:ABT|EST|CAL|INT)\s+(.+)$", s, re.I)
    if m:
        inner = _ged_single_to_eng(m.group(1))
        return f"c. {inner}" if inner else ""
    m = re.match(r"^BEF\s+(.+)$", s, re.I)
    if m:
        inner = _ged_single_to_eng(m.group(1))
        return f"before {inner}" if inner else ""
    m = re.match(r"^(?:AFT|FROM)\s+(.+)$", s, re.I)
    if m:
        inner = _ged_single_to_eng(m.group(1))
        return f"after {inner}" if inner else ""
    return _ged_single_to_eng(s)


# ---------------------------------------------------------------------------
# GEDCOM Export
# ---------------------------------------------------------------------------

def _chunk_551_line(text: str, max_bytes: int = 240) -> list[str]:
    """Escape @ -> @@ and split a single line (no newlines) into <= max_bytes UTF-8 chunks.

    Never splits a multi-byte UTF-8 codepoint, never splits an @@ escape pair,
    and avoids starting any CONC continuation chunk with a leading space.
    """
    esc = text.replace("@", "@@")
    if not esc:
        return [""]
    if len(esc.encode("utf-8")) <= max_bytes:
        return [esc]

    chunks: list[str] = []
    pos = 0
    n = len(esc)
    while pos < n:
        end = pos
        b_len = 0
        while end < n:
            ch_bytes = len(esc[end].encode("utf-8"))
            if b_len + ch_bytes > max_bytes and end > pos:
                break
            b_len += ch_bytes
            end += 1
        if end >= n:
            chunks.append(esc[pos:])
            break
        cut = end
        while cut > pos + 1 and (
            esc[cut] == " " or (esc[cut - 1] == "@" and esc[cut] == "@")
        ):
            cut -= 1
        if cut == pos + 1 and (esc[cut] == " " or (esc[cut - 1] == "@" and esc[cut] == "@")):
            # If backing up hit pos+1, try advancing past spaces if still small, else keep end
            adv = end
            while adv < n and esc[adv] == " " and len(esc[pos : adv + 1].encode("utf-8")) <= max_bytes:
                adv += 1
            cut = adv if adv > end and adv < n and esc[adv] != " " else end
        chunks.append(esc[pos:cut])
        pos = cut
    return chunks


def _emit_ged_line(
    out: list[str],
    level: int,
    tag: str,
    value: str = "",
    *,
    fmt: str = "7.0",
    xref: str = "",
    is_xref: bool = False,
) -> None:
    prefix = f"{level} {xref} {tag}" if xref else f"{level} {tag}"
    if value == "":
        out.append(prefix)
        return

    norm_val = str(value).replace("\r\n", "\n").replace("\r", "\n")
    if is_xref:
        out.append(f"{prefix} {norm_val}")
        return

    logical_lines = norm_val.split("\n")

    if fmt == "7.0":
        # GEDCOM 7.0: CONT only (never CONC); escape leading @ as @@
        first = logical_lines[0]
        if first.startswith("@"):
            first = "@" + first
        out.append(f"{prefix} {first}" if first != "" else prefix)
        for sub in logical_lines[1:]:
            if sub.startswith("@"):
                sub = "@" + sub
            out.append(f"{level + 1} CONT {sub}" if sub != "" else f"{level + 1} CONT")
    else:
        # GEDCOM 5.5.1: escape all literal @ -> @@ and wrap >240-byte chunks with CONC
        first_chunks = _chunk_551_line(logical_lines[0])
        out.append(f"{prefix} {first_chunks[0]}" if first_chunks[0] != "" else prefix)
        for ch in first_chunks[1:]:
            out.append(f"{level + 1} CONC {ch}")
        for sub in logical_lines[1:]:
            sub_chunks = _chunk_551_line(sub)
            out.append(f"{level + 1} CONT {sub_chunks[0]}" if sub_chunks[0] != "" else f"{level + 1} CONT")
            for ch in sub_chunks[1:]:
                out.append(f"{level + 1} CONC {ch}")


def _quay_for_status(status: str | None) -> str:
    st = (status or "").strip().lower()
    if st == "confirmed":
        return "3"
    if st == "probable":
        return "1"
    if st == "unproven":
        return "0"
    return "3"


def export_gedcom(
    data_dir: pathlib.Path,
    *,
    fmt: str = "7.0",
    omit_under13: bool = False,
) -> tuple[str, list[dict], dict[str, dict], dict]:
    """Generate a privacy-safe GEDCOM 7.0 or 5.5.1 string from data_dir."""
    data_dir = pathlib.Path(data_dir).resolve()
    site, rules = load_site_and_rules(data_dir)
    people: list[dict] = json.loads((data_dir / "people.json").read_text(encoding="utf-8"))
    sources: dict[str, dict] = json.loads((data_dir / "sources.json").read_text(encoding="utf-8"))

    by_id: dict[str, dict] = {p["id"]: p for p in people if isinstance(p, dict) and p.get("id")}
    child_ids: set[str] = {pid for pid, p in by_id.items() if is_child_person(p)}
    living_non_child_ids: set[str] = {
        pid for pid, p in by_id.items() if pid not in child_ids and is_living_privacy(p, rules)
    }
    living_export_names: list[str] = [
        str(by_id[pid].get("name") or "").strip()
        for pid in (living_non_child_ids | child_ids)
        if str(by_id[pid].get("name") or "").strip()
    ]

    # Global living DOB / town / private-source context for scrubbing
    _dob_en_mons = (
        "", r"Jan(?:uary)?", r"Feb(?:ruary)?", r"Mar(?:ch)?", r"Apr(?:il)?", r"May", r"Jun(?:e)?",
        r"Jul(?:y)?", r"Aug(?:ust)?", r"Sep(?:t(?:ember)?)?", r"Oct(?:ober)?", r"Nov(?:ember)?", r"Dec(?:ember)?",
    )
    _dob_es_mons = (
        "", r"ene(?:ro)?", r"feb(?:rero)?", r"mar(?:zo)?", r"abr(?:il)?", r"mayo?", r"jun(?:io)?",
        r"jul(?:io)?", r"ago(?:sto)?", r"sep(?:tiembre)?", r"oct(?:ubre)?", r"nov(?:iembre)?", r"dic(?:iembre)?",
    )
    living_dob_pats: list[str] = []
    living_towns_by_pid: dict[str, list[str]] = {}
    for pid, p in by_id.items():
        if pid in child_ids or pid in living_non_child_ids:
            born_s = str(p.get("born") or "").strip()
            if born_s:
                pd = parse_genealogy_date(born_s)
                if pd and pd.exact_level == "day" and pd.min_date:
                    dt = pd.min_date
                    m_en, m_es = _dob_en_mons[dt.month], _dob_es_mons[dt.month]
                    living_dob_pats.extend([
                        rf"\b0?{dt.day}\s+{m_en}\.?,?\s+{dt.year}\b",
                        rf"\b{m_en}\.?\s+0?{dt.day}(?:st|nd|rd|th)?,?\s+{dt.year}\b",
                        rf"\b0?{dt.day}\s+de\s+{m_es}\s+de\s+{dt.year}\b",
                        rf"\b{dt.year}-0?{dt.month}-0?{dt.day}\b",
                        rf"\b0?{dt.month}[/-]0?{dt.day}[/-]{dt.year}\b",
                        rf"\b0?{dt.day}[/-]0?{dt.month}[/-]{dt.year}\b",
                    ])
                if _has_exact_dob(born_s) or (pd and pd.exact_level == "day"):
                    living_dob_pats.append(r"(?<!\w)" + re.sub(r"\\\s+", r"\\s+", re.escape(born_s)) + r"(?!\w)")
        if pid in living_non_child_ids:
            tws: list[str] = []
            for fld_val in (p.get("birthplace"), p.get("deathplace"), p.get("buried")):
                tws.extend(_extract_stripped_towns(fld_val, rules))
            for fld in ("careers", "education"):
                for item in p.get(fld) or ():
                    if isinstance(item, dict):
                        tws.extend(_extract_stripped_towns(item.get("place"), rules))
            for item in p.get("ev") or ():
                if isinstance(item, dict):
                    tws.extend(_extract_stripped_towns(item.get("place"), rules))
                    tws.extend(_extract_stripped_towns(item.get("from"), rules))
            for item in p.get("migrations") or ():
                if isinstance(item, dict):
                    tws.extend(_extract_stripped_towns(item.get("from"), rules))
                    tws.extend(_extract_stripped_towns(item.get("to"), rules))
            if tws:
                living_towns_by_pid[pid] = list(dict.fromkeys(tws))
    living_dob_re = re.compile("|".join(dict.fromkeys(living_dob_pats)), re.I) if living_dob_pats else None

    child_photos: set[str] = set()
    for pid in child_ids:
        ph = str(by_id[pid].get("photo") or "").strip()
        if ph:
            child_photos.add(ph)
    for s_obj in sources.values():
        if isinstance(s_obj, dict) and s_obj.get("shows_child"):
            for k in ("url", "local_file"):
                v = str(s_obj.get(k) or "").strip()
                if v:
                    child_photos.add(v)
    adult_photos = {
        str(p.get("photo") or "").strip()
        for pid, p in by_id.items()
        if pid not in child_ids and str(p.get("photo") or "").strip()
    }
    child_photos -= adult_photos

    child_id_re = _compile_word_alt_re(child_ids)

    def _is_blocked_source(sid: str) -> bool:
        s_obj = sources.get(sid)
        if not isinstance(s_obj, dict):
            return True
        url = str(s_obj.get("url") or "").strip()
        lf = str(s_obj.get("local_file") or "").strip()
        if s_obj.get("shows_child"):
            return True
        if is_private_site_source(sid, s_obj.get("title", ""), rules):
            return True
        if "private_archive" in (url + " " + lf).lower():
            return True
        if url in child_photos or lf in child_photos:
            return True
        return False

    dead_used_sids: set[str] = set()
    for pid, p in by_id.items():
        if pid in child_ids or pid in living_non_child_ids:
            continue
        for sid in p.get("sources") or ():
            dead_used_sids.add(sid)
        for fld in ("careers", "education", "news"):
            for item in p.get(fld) or ():
                if isinstance(item, dict) and item.get("source"):
                    dead_used_sids.add(item["source"])

    living_record_literal = rules.get("living_record_literal_replacements") or {}
    clean_site_titles = rules.get("clean_site_titles") or {}

    def _safe_text_global(text: str) -> str:
        s = str(text or "")
        if not s:
            return ""
        if "private_archive" in s.lower():
            return ""
        if child_id_re and child_id_re.search(s):
            return ""
        for cp in child_photos:
            if cp and cp in s:
                return ""
        if living_dob_re and living_dob_re.search(s):
            s = living_dob_re.sub(lambda m: str(extract_year(m.group(0)) or ""), s)
        return s

    def _scrub_living_text(text: str, pid: str) -> str:
        s = _safe_text_global(text)
        if not s:
            return ""
        s = _state_only_text(_scrub_year_only(s), rules)
        if _has_exact_dob(s):
            return ""
        if check_living_pii_text(s, f"gedcom:{pid}", rules):
            return ""
        raw_towns = living_towns_by_pid.get(pid, [])
        if raw_towns:
            tre = _compile_word_alt_re(set(raw_towns))
            if tre and tre.search(s):
                return ""
        return s.strip()

    def _safe_living_place(place: str | None, pid: str) -> str:
        if not place:
            return ""
        lp = living_place(place, rules)
        if lp and not validate_living_career_place(lp, rules) and "," in lp:
            ctry = lp.split(",")[-1].strip()
            lp = ctry if validate_living_career_place(ctry, rules) else ""
        if not lp or not validate_living_career_place(lp, rules):
            return ""
        if check_living_pii_text(lp, f"gedcom:{pid}.place", rules):
            return ""
        raw_towns = living_towns_by_pid.get(pid, [])
        if raw_towns:
            tre = _compile_word_alt_re(set(raw_towns))
            if tre and tre.search(lp):
                return ""
        return lp

    def _source_title_for(sid: str, for_living_pids: list[str]) -> str | None:
        s_obj = sources.get(sid) or {}
        titl = str(clean_site_titles.get(sid, s_obj.get("title", "")) or "").strip()
        if not titl:
            return None
        if sid not in dead_used_sids and sid not in living_record_literal:
            titl = _state_only_text(_scrub_year_only(titl), rules)
        elif sid in living_record_literal:
            for old, new in living_record_literal[sid]:
                titl = titl.replace(old, new)
        titl = _safe_text_global(titl)
        if not titl:
            return None
        for lpid in for_living_pids:
            if _has_exact_dob(titl):
                return None
            if check_living_pii_text(titl, f"gedcom:{sid}", rules):
                return None
            raw_towns = living_towns_by_pid.get(lpid, [])
            if raw_towns:
                tre = _compile_word_alt_re(set(raw_towns))
                if tre and tre.search(titl):
                    return None
        return titl

    # 1. Assign deterministic person xrefs
    exported_people = [p for p in people if isinstance(p, dict) and p.get("id") and not (omit_under13 and p["id"] in child_ids)]
    indi_xref: dict[str, str] = {p["id"]: f"@I{idx}@" for idx, p in enumerate(exported_people, 1)}

    # 2. Build FAM records grouped by sorted parent-pair / couple keys
    fam_data: dict[tuple[str, ...], dict[str, Any]] = {}

    def _get_fam(key: tuple[str, ...]) -> dict[str, Any]:
        entry = fam_data.get(key)
        if entry is None:
            entry = {
                "parents": list(key),
                "children": [],
                "child_statuses": [],
                "spouses_meta": {},
                "divorced": False,
                "marr_date": "",
                "marr_place": "",
            }
            fam_data[key] = entry
        return entry

    # Register spouse pairs first
    for p in exported_people:
        pid = p["id"]
        for sp in p.get("spouses") or ():
            sid = sp.get("id")
            if not sid or sid not in indi_xref or sid == pid:
                continue
            key = tuple(sorted((pid, sid)))
            fam = _get_fam(key)
            if sp.get("divorced"):
                fam["divorced"] = True
            st = sp.get("status")
            if st and st != "confirmed":
                fam["spouses_meta"][(pid, sid)] = st

    # Register parent->child links
    for p in exported_people:
        pid = p["id"]
        pars = [r for r in (p.get("parents") or ()) if isinstance(r, dict) and r.get("id") in indi_xref]
        if not pars:
            continue
        # Group up to 2 parents into one FAM; extra parents if any get own FAM
        for chunk_start in range(0, len(pars), 2):
            group = pars[chunk_start : chunk_start + 2]
            key = tuple(sorted({r["id"] for r in group}))
            fam = _get_fam(key)
            if pid not in fam["children"]:
                fam["children"].append(pid)
            for r in group:
                st = r.get("status")
                if st and st != "confirmed":
                    fam["child_statuses"].append(st)

    # Sort families deterministically and assign @F1@..@FM@
    sorted_fam_keys = sorted(
        fam_data.keys(),
        key=lambda k: tuple(int(indi_xref[x][2:-1]) for x in k),
    )
    fam_xref: dict[tuple[str, ...], str] = {k: f"@F{idx}@" for idx, k in enumerate(sorted_fam_keys, 1)}

    # Populate HUSB/WIFE, MARR, and per-person FAMS/FAMC
    fams_by_pid: dict[str, list[str]] = {p["id"]: [] for p in exported_people}
    famc_by_pid: dict[str, list[tuple[str, list[str]]]] = {p["id"]: [] for p in exported_people}

    for k in sorted_fam_keys:
        fx = fam_xref[k]
        fam = fam_data[k]
        pars = list(fam["parents"])
        husb: str | None = None
        wife: str | None = None
        if len(pars) == 1:
            p0 = by_id[pars[0]]
            if p0.get("sex") == "f":
                wife = pars[0]
            else:
                husb = pars[0]
        elif len(pars) >= 2:
            a, b = pars[0], pars[1]
            sa, sb = by_id[a].get("sex"), by_id[b].get("sex")
            if sa == "m" and sb != "m":
                husb, wife = a, b
            elif sb == "m" and sa != "m":
                husb, wife = b, a
            elif sa == "f" and sb != "f":
                husb, wife = b, a
            elif sb == "f" and sa != "f":
                husb, wife = a, b
            else:
                # Deterministic tie-break by person xref index
                a_idx, b_idx = int(indi_xref[a][2:-1]), int(indi_xref[b][2:-1])
                husb, wife = (a, b) if a_idx <= b_idx else (b, a)
        fam["husb"] = husb
        fam["wife"] = wife
        if husb:
            fams_by_pid[husb].append(fx)
        if wife:
            fams_by_pid[wife].append(fx)

        for cid in fam["children"]:
            c_pars = {r["id"]: r.get("status") for r in (by_id[cid].get("parents") or ()) if isinstance(r, dict)}
            uncertain = [c_pars[par_id] for par_id in k if c_pars.get(par_id) and c_pars[par_id] != "confirmed"]
            famc_by_pid[cid].append((fx, uncertain))

        # Marriage date/place from deceased couple's ev / spouses[]
        couple_has_living = any(pid in living_non_child_ids or pid in child_ids for pid in k)
        if not couple_has_living:
            for pid in k:
                p_obj = by_id[pid]
                for sp in p_obj.get("spouses") or ():
                    if sp.get("id") in k and (sp.get("date") or sp.get("married")) and not fam["marr_date"]:
                        fam["marr_date"] = engine_date_to_gedcom(sp.get("date") or sp.get("married"))
                for ev in p_obj.get("ev") or ():
                    if isinstance(ev, dict) and str(ev.get("type") or "").strip().lower() == "marriage":
                        sp_ref = ev.get("spouse_id") or ev.get("spouse")
                        if sp_ref and sp_ref not in k:
                            continue
                        if not fam["marr_date"] and ev.get("date"):
                            fam["marr_date"] = engine_date_to_gedcom(ev.get("date"))
                        if not fam["marr_place"] and ev.get("place"):
                            fam["marr_place"] = _safe_text_global(ev.get("place"))

    # 3. Determine cited sources and filter out private/leaking ones
    cited_by_living: dict[str, list[str]] = {}
    candidate_sids: list[str] = []
    seen_sids: set[str] = set()

    def _register_sid(sid: str) -> None:
        if sid not in seen_sids and sid in sources and not _is_blocked_source(sid):
            seen_sids.add(sid)
            candidate_sids.append(sid)

    for p in exported_people:
        pid = p["id"]
        if pid in child_ids:
            continue
        is_lv = pid in living_non_child_ids
        for sid in p.get("sources") or ():
            _register_sid(sid)
            if is_lv:
                cited_by_living.setdefault(sid, []).append(pid)
        for fld in ("careers", "education"):
            for item in p.get(fld) or ():
                if isinstance(item, dict) and item.get("source"):
                    sid = item["source"]
                    _register_sid(sid)
                    if is_lv:
                        cited_by_living.setdefault(sid, []).append(pid)

    valid_sour_titles: dict[str, str] = {}
    for sid in candidate_sids:
        titl = _source_title_for(sid, cited_by_living.get(sid, []))
        if titl:
            valid_sour_titles[sid] = titl

    sour_xref: dict[str, str] = {
        sid: f"@S{idx}@" for idx, sid in enumerate((s for s in candidate_sids if s in valid_sour_titles), 1)
    }

    # 4. Emit GEDCOM lines
    lines: list[str] = []
    site_title = _safe_text_global(str(site.get("title") or "Family Tree")) or "Family Tree"
    today_ged = f"{datetime.date.today().day} {_GED_MONTHS[datetime.date.today().month]} {datetime.date.today().year}"

    _emit_ged_line(lines, 0, "HEAD", fmt=fmt)
    _emit_ged_line(lines, 1, "GEDC", fmt=fmt)
    if fmt == "7.0":
        _emit_ged_line(lines, 2, "VERS", "7.0", fmt=fmt)
    else:
        _emit_ged_line(lines, 2, "VERS", "5.5.1", fmt=fmt)
        _emit_ged_line(lines, 2, "FORM", "LINEAGE-LINKED", fmt=fmt)
        _emit_ged_line(lines, 1, "CHAR", "UTF-8", fmt=fmt)
    _emit_ged_line(lines, 1, "SOUR", "family-tree-engine", fmt=fmt)
    _emit_ged_line(lines, 2, "NAME", site_title, fmt=fmt)
    _emit_ged_line(lines, 1, "DATE", today_ged, fmt=fmt)

    for p in exported_people:
        pid = p["id"]
        ix = indi_xref[pid]
        _emit_ged_line(lines, 0, "INDI", fmt=fmt, xref=ix)

        is_lv = pid in living_non_child_ids
        p_for_name = p
        if not is_lv and pid not in child_ids and living_export_names:
            raw_nm = str(p.get("name") or "")
            scrubbed_nm = scrub_living_names_from_text(raw_nm, living_export_names, own_name=raw_nm)
            if scrubbed_nm != raw_nm:
                p_for_name = dict(p)
                p_for_name["name"] = scrubbed_nm or "Unknown"
                for nk in ("display_name", "given_name", "surname", "primary_surname"):
                    if p_for_name.get(nk):
                        p_for_name[nk] = scrub_living_names_from_text(
                            str(p_for_name[nk]), living_export_names, own_name=raw_nm
                        )
        given, surname, suffix, fam_first = _split_name_parts(p_for_name)
        ged_name = _format_ged_name(given, surname, suffix, family_first=fam_first)
        _emit_ged_line(lines, 1, "NAME", ged_name, fmt=fmt)

        if pid in child_ids:
            # Under-13 strict zero-leak: NAME + FAMC only
            for fx, uncertain in famc_by_pid.get(pid, ()):
                _emit_ged_line(lines, 1, "FAMC", fx, fmt=fmt, is_xref=True)
                if uncertain:
                    _emit_ged_line(lines, 2, "NOTE", f"Relationship status: {uncertain[0]}", fmt=fmt)
            continue

        if given:
            _emit_ged_line(lines, 2, "GIVN", given, fmt=fmt)
        if surname:
            _emit_ged_line(lines, 2, "SURN", surname, fmt=fmt)
        if suffix:
            _emit_ged_line(lines, 2, "NSFX", suffix, fmt=fmt)

        if not is_lv:
            for on in p.get("other_names") or ():
                if not isinstance(on, dict) or not on.get("name"):
                    continue
                on_raw = str(on["name"])
                on_clean = scrub_living_names_from_text(on_raw, living_export_names, own_name=str(p.get("name") or ""))
                if not on_clean:
                    continue
                ak_g, ak_s, ak_suf, _ = _split_name_parts({"name": on_clean})
                _emit_ged_line(lines, 1, "NAME", _format_ged_name(ak_g, ak_s, ak_suf), fmt=fmt)
                _emit_ged_line(lines, 2, "TYPE", "aka", fmt=fmt)
                where = _clean_other_name_where(on.get("where", ""), rules)
                where = _safe_text_global(where)
                if where:
                    _emit_ged_line(lines, 2, "NOTE", where, fmt=fmt)

        sex = p.get("sex")
        if sex in ("m", "f"):
            _emit_ged_line(lines, 1, "SEX", sex.upper(), fmt=fmt)

        if is_lv:
            b_yr = engine_date_to_gedcom(p.get("born"), year_only=True)
            b_pl = _safe_living_place(p.get("birthplace"), pid)
            if b_yr or b_pl:
                _emit_ged_line(lines, 1, "BIRT", fmt=fmt)
                if b_yr:
                    _emit_ged_line(lines, 2, "DATE", b_yr, fmt=fmt)
                if b_pl:
                    _emit_ged_line(lines, 2, "PLAC", b_pl, fmt=fmt)

            for c in p.get("careers") or ():
                if not isinstance(c, dict) or not str(c.get("role") or "").strip():
                    continue
                role = _scrub_living_text(str(c["role"]), pid)
                if not role:
                    continue
                org = _scrub_living_text(str(c.get("org") or ""), pid)
                occu_val = f"{role} — {org}" if org else role
                if check_living_pii_text(occu_val, f"gedcom:{pid}.OCCU", rules):
                    occu_val = role
                c_pl = _safe_living_place(c.get("place"), pid)
                c_yr = engine_date_to_gedcom(c.get("years"), year_only=True)
                _emit_ged_line(lines, 1, "OCCU", occu_val, fmt=fmt)
                if c_yr:
                    _emit_ged_line(lines, 2, "DATE", c_yr, fmt=fmt)
                if c_pl:
                    _emit_ged_line(lines, 2, "PLAC", c_pl, fmt=fmt)
                csid = c.get("source")
                if csid in sour_xref:
                    _emit_ged_line(lines, 2, "SOUR", sour_xref[csid], fmt=fmt, is_xref=True)
                    _emit_ged_line(lines, 3, "QUAY", _quay_for_status(c.get("confidence")), fmt=fmt)

            for ed in p.get("education") or ():
                if not isinstance(ed, dict) or not str(ed.get("school") or "").strip():
                    continue
                school = _scrub_living_text(str(ed["school"]), pid)
                if not school:
                    continue
                prog = _scrub_living_text(str(ed.get("program") or ""), pid)
                educ_val = f"{school} — {prog}" if prog else school
                if check_living_pii_text(educ_val, f"gedcom:{pid}.EDUC", rules):
                    educ_val = school
                e_pl = _safe_living_place(ed.get("place"), pid)
                e_yr = engine_date_to_gedcom(ed.get("years"), year_only=True)
                _emit_ged_line(lines, 1, "EDUC", educ_val, fmt=fmt)
                if e_yr:
                    _emit_ged_line(lines, 2, "DATE", e_yr, fmt=fmt)
                if e_pl:
                    _emit_ged_line(lines, 2, "PLAC", e_pl, fmt=fmt)
                esid = ed.get("source")
                if esid in sour_xref:
                    _emit_ged_line(lines, 2, "SOUR", sour_xref[esid], fmt=fmt, is_xref=True)
                    _emit_ged_line(lines, 3, "QUAY", _quay_for_status(ed.get("confidence")), fmt=fmt)
        else:
            # Deceased person
            b_dt = engine_date_to_gedcom(p.get("born"))
            b_pl = _safe_text_global(str(p.get("birthplace") or "").strip())
            if b_dt or b_pl:
                _emit_ged_line(lines, 1, "BIRT", fmt=fmt)
                if b_dt:
                    _emit_ged_line(lines, 2, "DATE", b_dt, fmt=fmt)
                if b_pl:
                    _emit_ged_line(lines, 2, "PLAC", b_pl, fmt=fmt)

            d_dt = engine_date_to_gedcom(p.get("died"))
            d_pl = _safe_text_global(str(p.get("deathplace") or "").strip())
            if d_dt or d_pl:
                _emit_ged_line(lines, 1, "DEAT", fmt=fmt)
                if d_dt:
                    _emit_ged_line(lines, 2, "DATE", d_dt, fmt=fmt)
                if d_pl:
                    _emit_ged_line(lines, 2, "PLAC", d_pl, fmt=fmt)
            else:
                _emit_ged_line(lines, 1, "DEAT", "Y", fmt=fmt)

            bur_pl = _safe_text_global(str(p.get("buried") or "").strip())
            if bur_pl:
                _emit_ged_line(lines, 1, "BURI", fmt=fmt)
                _emit_ged_line(lines, 2, "PLAC", bur_pl, fmt=fmt)

            for c in p.get("careers") or ():
                if not isinstance(c, dict) or not str(c.get("role") or "").strip():
                    continue
                role = _safe_text_global(str(c["role"]).strip())
                org = _safe_text_global(str(c.get("org") or "").strip())
                occu_val = f"{role} — {org}" if org else role
                if not occu_val:
                    continue
                _emit_ged_line(lines, 1, "OCCU", occu_val, fmt=fmt)
                c_dt = engine_date_to_gedcom(c.get("years"))
                c_pl = _safe_text_global(str(c.get("place") or "").strip())
                c_sum = _safe_text_global(str(c.get("summary") or "").strip())
                if c_dt:
                    _emit_ged_line(lines, 2, "DATE", c_dt, fmt=fmt)
                if c_pl:
                    _emit_ged_line(lines, 2, "PLAC", c_pl, fmt=fmt)
                csid = c.get("source")
                if csid in sour_xref:
                    _emit_ged_line(lines, 2, "SOUR", sour_xref[csid], fmt=fmt, is_xref=True)
                    _emit_ged_line(lines, 3, "QUAY", _quay_for_status(c.get("confidence")), fmt=fmt)
                if c_sum:
                    _emit_ged_line(lines, 2, "NOTE", c_sum, fmt=fmt)

            for ed in p.get("education") or ():
                if not isinstance(ed, dict) or not str(ed.get("school") or "").strip():
                    continue
                school = _safe_text_global(str(ed["school"]).strip())
                prog = _safe_text_global(str(ed.get("program") or "").strip())
                educ_val = f"{school} — {prog}" if prog else school
                if not educ_val:
                    continue
                _emit_ged_line(lines, 1, "EDUC", educ_val, fmt=fmt)
                e_dt = engine_date_to_gedcom(ed.get("years"))
                e_pl = _safe_text_global(str(ed.get("place") or "").strip())
                e_sum = _safe_text_global(str(ed.get("summary") or "").strip())
                if e_dt:
                    _emit_ged_line(lines, 2, "DATE", e_dt, fmt=fmt)
                if e_pl:
                    _emit_ged_line(lines, 2, "PLAC", e_pl, fmt=fmt)
                esid = ed.get("source")
                if esid in sour_xref:
                    _emit_ged_line(lines, 2, "SOUR", sour_xref[esid], fmt=fmt, is_xref=True)
                    _emit_ged_line(lines, 3, "QUAY", _quay_for_status(ed.get("confidence")), fmt=fmt)
                if e_sum:
                    _emit_ged_line(lines, 2, "NOTE", e_sum, fmt=fmt)

            for ev in p.get("ev") or ():
                if not isinstance(ev, dict):
                    continue
                et = str(ev.get("type") or "").strip()
                if not et or et.lower() == "marriage":
                    continue
                ev_dt = engine_date_to_gedcom(ev.get("date"))
                ev_pl = _safe_text_global(str(ev.get("place") or "").strip())
                if et.lower() == "residence" and (ev_dt or ev_pl):
                    _emit_ged_line(lines, 1, "RESI", fmt=fmt)
                else:
                    _emit_ged_line(lines, 1, "EVEN", fmt=fmt)
                    _emit_ged_line(lines, 2, "TYPE", et, fmt=fmt)
                if ev_dt:
                    _emit_ged_line(lines, 2, "DATE", ev_dt, fmt=fmt)
                if ev_pl:
                    _emit_ged_line(lines, 2, "PLAC", ev_pl, fmt=fmt)

            merged_notes: list[str] = []
            for note_s in list(p.get("notes") or ()) + list(p.get("public_notes") or ()):
                ns = _safe_text_global(str(note_s or "").strip())
                if ns and ns not in merged_notes:
                    merged_notes.append(ns)
            for ns in merged_notes:
                _emit_ged_line(lines, 1, "NOTE", ns, fmt=fmt)

        # Links and sources (non-child)
        for fx, uncertain in famc_by_pid.get(pid, ()):
            _emit_ged_line(lines, 1, "FAMC", fx, fmt=fmt, is_xref=True)
            if uncertain:
                _emit_ged_line(lines, 2, "NOTE", f"Relationship status: {uncertain[0]}", fmt=fmt)
        for fx in fams_by_pid.get(pid, ()):
            _emit_ged_line(lines, 1, "FAMS", fx, fmt=fmt, is_xref=True)

        for sid in p.get("sources") or ():
            if sid in sour_xref:
                _emit_ged_line(lines, 1, "SOUR", sour_xref[sid], fmt=fmt, is_xref=True)

    # FAM records
    for k in sorted_fam_keys:
        fx = fam_xref[k]
        fam = fam_data[k]
        if not fam.get("husb") and not fam.get("wife") and not fam.get("children"):
            continue
        _emit_ged_line(lines, 0, "FAM", fmt=fmt, xref=fx)
        if fam.get("husb"):
            _emit_ged_line(lines, 1, "HUSB", indi_xref[fam["husb"]], fmt=fmt, is_xref=True)
        if fam.get("wife"):
            _emit_ged_line(lines, 1, "WIFE", indi_xref[fam["wife"]], fmt=fmt, is_xref=True)
        for cid in fam["children"]:
            _emit_ged_line(lines, 1, "CHIL", indi_xref[cid], fmt=fmt, is_xref=True)
        if fam["marr_date"] or fam["marr_place"]:
            _emit_ged_line(lines, 1, "MARR", fmt=fmt)
            if fam["marr_date"]:
                _emit_ged_line(lines, 2, "DATE", fam["marr_date"], fmt=fmt)
            if fam["marr_place"]:
                _emit_ged_line(lines, 2, "PLAC", fam["marr_place"], fmt=fmt)
        if fam["divorced"]:
            _emit_ged_line(lines, 1, "DIV", "Y", fmt=fmt)
        for (_, _), st in sorted(fam["spouses_meta"].items()):
            _emit_ged_line(lines, 1, "NOTE", f"Relationship status: {st}", fmt=fmt)
            break
        if fam["child_statuses"]:
            _emit_ged_line(lines, 1, "NOTE", f"Parent-child link status: {fam['child_statuses'][0]}", fmt=fmt)

    # SOUR records
    for sid, sx in sour_xref.items():
        s_obj = sources[sid]
        _emit_ged_line(lines, 0, "SOUR", fmt=fmt, xref=sx)
        _emit_ged_line(lines, 1, "TITL", valid_sour_titles[sid], fmt=fmt)
        url = str(s_obj.get("url") or "").strip()
        if url.startswith(("http://", "https://")) and "private_archive" not in url.lower():
            if sid not in cited_by_living:
                _emit_ged_line(lines, 1, "WWW", url, fmt=fmt)

    _emit_ged_line(lines, 0, "TRLR", fmt=fmt)
    return "\n".join(lines) + "\n", people, sources, rules


# ---------------------------------------------------------------------------
# GEDCOM Import (UTF-8-SIG, UTF-16, cp1252, Latin-1, ASCII, ANSEL)
# ---------------------------------------------------------------------------

# MARC-8 / GEDCOM 5.5 ANSEL spacing characters (0xA1..0xCF)
_ANSEL_SPACING: dict[int, str] = {
    0xA1: "\u0141",  # Ł
    0xA2: "\u00D8",  # Ø
    0xA3: "\u0110",  # Đ
    0xA4: "\u00DE",  # Þ
    0xA5: "\u00C6",  # Æ
    0xA6: "\u0152",  # Œ
    0xA7: "\u02B9",  # ʹ
    0xA8: "\u00B7",  # ·
    0xA9: "\u266D",  # ♭
    0xAA: "\u00AE",  # ®
    0xAB: "\u00B1",  # ±
    0xAC: "\u01A0",  # Ơ
    0xAD: "\u01AF",  # Ư
    0xAE: "\u02BC",  # ʼ
    0xB0: "\u02BB",  # ʻ
    0xB1: "\u0142",  # ł
    0xB2: "\u00F8",  # ø
    0xB3: "\u0111",  # đ
    0xB4: "\u00FE",  # þ
    0xB5: "\u00E6",  # æ
    0xB6: "\u0153",  # œ
    0xB7: "\u02BA",  # ʺ
    0xB8: "\u0131",  # ı
    0xB9: "\u00A3",  # £
    0xBA: "\u00F0",  # ð
    0xBC: "\u01A1",  # ơ
    0xBD: "\u01B0",  # ư
    0xC0: "\u00B0",  # °
    0xC1: "\u2113",  # ℓ
    0xC3: "\u00A9",  # ©
    0xC4: "\u266F",  # ♯
    0xC5: "\u00BF",  # ¿
    0xC6: "\u00A1",  # ¡
    0xCF: "\u00DF",  # ß
}

# MARC-8 / ANSEL combining diacritics (0xE0..0xFE); precede the base character in ANSEL
_ANSEL_COMBINING: dict[int, str] = {
    0xE0: "\u0309",  # hook above
    0xE1: "\u0300",  # grave
    0xE2: "\u0301",  # acute
    0xE3: "\u0302",  # circumflex
    0xE4: "\u0303",  # tilde
    0xE5: "\u0304",  # macron
    0xE6: "\u0306",  # breve
    0xE7: "\u0307",  # dot above
    0xE8: "\u0308",  # diaeresis / umlaut
    0xE9: "\u030C",  # caron
    0xEA: "\u030A",  # ring above
    0xEB: "\u0361",  # ligature first half
    0xEC: "\u0360",  # ligature second half
    0xED: "\u0315",  # comma above right
    0xEE: "\u030B",  # double acute
    0xEF: "\u0310",  # candrabindu
    0xF0: "\u0327",  # cedilla
    0xF1: "\u0328",  # ogonek
    0xF2: "\u0323",  # dot below
    0xF3: "\u0324",  # diaeresis below
    0xF4: "\u0325",  # ring below
    0xF5: "\u0333",  # double low line
    0xF6: "\u0332",  # low line
    0xF7: "\u0326",  # comma below
    0xF8: "\u031C",  # left half ring below
    0xF9: "\u032E",  # breve below
    0xFA: "\uFE20",  # ligature left
    0xFB: "\uFE21",  # ligature right
    0xFE: "\u0313",  # comma above
}


def decode_ansel(raw: bytes) -> str:
    """Decode GEDCOM ANSEL bytes (with pre-base combining diacritics) to NFC Unicode."""
    out: list[str] = []
    pending_marks: list[str] = []
    for b in raw:
        if b in _ANSEL_COMBINING:
            pending_marks.append(_ANSEL_COMBINING[b])
            continue
        if b < 0x80:
            ch = chr(b)
        elif b in _ANSEL_SPACING:
            ch = _ANSEL_SPACING[b]
        else:
            ch = chr(b)
        out.append(ch)
        if pending_marks:
            out.extend(pending_marks)
            pending_marks.clear()
    if pending_marks:
        out.extend(pending_marks)
    return unicodedata.normalize("NFC", "".join(out))


def decode_gedcom_bytes(raw: bytes) -> tuple[str, str]:
    """Detect BOM / HEAD.CHAR and decode GEDCOM bytes into (text, detected_encoding)."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig"), "utf-8-sig"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"

    # Detect UTF-16 without BOM heuristic (null bytes on alternating positions)
    sample = raw[:200]
    if b"\x00" in sample:
        try:
            text = raw.decode("utf-16-le" if sample.find(b"\x00") % 2 == 1 else "utf-16-be")
            return text, "utf-16"
        except UnicodeDecodeError:
            pass

    head_peek = raw[:4096].decode("ascii", errors="ignore")
    m_char = re.search(r"^\s*1\s+CHAR\s+([^\r\n]+)", head_peek, re.M | re.I)
    declared = m_char.group(1).strip().upper() if m_char else ""

    if declared == "ANSEL":
        return decode_ansel(raw), "ansel"
    if declared in ("ANSI", "WINDOWS-1252", "CP1252"):
        return raw.decode("cp1252", errors="replace"), "cp1252"
    if declared in ("LATIN1", "ISO-8859-1", "ISO8859-1"):
        return raw.decode("latin-1", errors="replace"), "latin-1"
    if declared == "ASCII":
        try:
            return raw.decode("ascii"), "ascii"
        except UnicodeDecodeError:
            return raw.decode("latin-1", errors="replace"), "latin-1"
    if declared in ("UNICODE", "UTF-16", "UTF16"):
        return raw.decode("utf-16"), "utf-16"

    try:
        return raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace"), "cp1252"


_GED_LINE_RE = re.compile(r"^\s*(\d+)\s+(?:(@[^@\s]+@)\s+)?([A-Za-z0-9_]+)(?:\s(.*))?$")
_STANDARD_TOP_TAGS = frozenset({"HEAD", "SUBM", "SUBN", "INDI", "FAM", "SOUR", "NOTE", "REPO", "OBJE", "TRLR"})
_STANDARD_SUB_TAGS = frozenset({
    "GEDC", "VERS", "FORM", "CHAR", "SOUR", "NAME", "DATE", "PLAC", "GIVN", "SURN", "NSFX",
    "NPFX", "NICK", "SPFX", "TYPE", "NOTE", "SEX", "BIRT", "DEAT", "BURI", "CHR", "BAPM",
    "OCCU", "EDUC", "RESI", "EVEN", "EMIG", "IMMI", "NATU", "CENS", "MARR", "DIV", "HUSB",
    "WIFE", "CHIL", "FAMC", "FAMS", "PEDI", "QUAY", "PAGE", "TITL", "ABBR", "AUTH", "PUBL",
    "WWW", "URL", "REPO", "OBJE", "FILE", "LANG", "COPR", "DATA", "TEXT", "CONT", "CONC",
    "REFN", "RIN", "UID", "CHAN", "TIME", "ADDR", "CITY", "STAE", "POST", "CTRY", "PHON",
    "EMAIL", "AGE", "CAUS", "AGNC", "STAT",
})


def _detect_is_gedcom_7(lines: list[str]) -> bool:
    in_head = False
    in_gedc = False
    for raw_line in lines:
        line = raw_line.lstrip("\ufeff").strip()
        if not line:
            continue
        m = _GED_LINE_RE.match(line)
        if not m:
            continue
        lvl = int(m.group(1))
        tag = m.group(3).upper()
        val = (m.group(4) or "").strip()
        if lvl == 0:
            if in_head:
                break
            in_head = (tag == "HEAD")
            in_gedc = False
        elif in_head:
            if lvl == 1:
                in_gedc = (tag == "GEDC")
            elif lvl == 2 and in_gedc and tag == "VERS":
                return val.startswith("7.")
    return False


def _unescape_ged_val(raw_val: str, is_v7: bool) -> str:
    if is_v7:
        return ("@" + raw_val[2:]) if raw_val.startswith("@@") else raw_val
    return raw_val.replace("@@", "@")


def parse_gedcom_tree(text: str) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Parse GEDCOM text into a list of level-0 record trees and custom/unmapped tag counts."""
    records: list[dict[str, Any]] = []
    stack: list[dict[str, Any]] = []
    custom_tags: Counter[str] = Counter()
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    is_v7 = _detect_is_gedcom_7(lines)

    for raw_line in lines:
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

        if lvl == 0:
            if tag not in _STANDARD_TOP_TAGS:
                custom_tags[tag] += 1
        else:
            if tag.startswith("_") or tag not in _STANDARD_SUB_TAGS:
                custom_tags[tag] += 1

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
    return records, custom_tags


def _node_children(node: dict[str, Any], tag: str) -> list[dict[str, Any]]:
    return [ch for ch in node["children"] if ch["tag"] == tag]


def _node_val(node: dict[str, Any], tag: str) -> str:
    for ch in node["children"]:
        if ch["tag"] == tag:
            return str(ch["value"] or "")
    return ""


def _resolve_note(val: str, note_records: dict[str, str]) -> str:
    s = (val or "").strip()
    if s in note_records:
        return note_records[s]
    return val


_GED_SLUG_PRE = str.maketrans({"й": "y", "ї": "yi", "ё": "e", "ў": "u"})
_GED_SLUG_EXTRA = str.maketrans({
    "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ð": "d", "Ð": "d",
    "ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "þ": "th", "Þ": "th", "ı": "i",
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "і": "i", "ї": "yi", "є": "ye", "ґ": "g", "ў": "u",
    "ә": "a", "ғ": "gh", "қ": "q", "ң": "ng", "ө": "o", "ұ": "u", "ү": "u", "һ": "h", "ə": "a",
    "ђ": "dj", "ј": "j", "љ": "lj", "њ": "nj", "ћ": "c", "џ": "dz",
    "α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th",
    "ι": "i", "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p",
    "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "φ": "f", "χ": "ch", "ψ": "ps", "ω": "o",
    "ا": "a", "أ": "a", "إ": "i", "آ": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "j",
    "ح": "h", "خ": "kh", "د": "d", "ذ": "dh", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
    "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q",
    "ك": "k", "ک": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ہ": "h", "ھ": "h",
    "ة": "a", "و": "w", "ي": "y", "ی": "y", "ى": "a", "ے": "e", "ں": "n",
    "پ": "p", "چ": "ch", "ژ": "zh", "گ": "g", "ٹ": "t", "ڈ": "d", "ڑ": "r",
    "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ं": "n", "ँ": "n", "ः": "h", "्": "",
    "অ": "a", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u", "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou",
    "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "চ": "ch", "ছ": "chh", "জ": "j", "ঝ": "jh",
    "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n", "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
    "প": "p", "ফ": "ph", "ব": "b", "ভ": "bh", "ম": "m", "য": "j", "র": "r", "ল": "l",
    "শ": "sh", "ষ": "sh", "স": "s", "হ": "h", "\u09dc": "r", "\u09df": "y",
    "া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou", "ং": "ng", "্": "",
    "அ": "a", "ஆ": "a", "இ": "i", "ஈ": "i", "உ": "u", "ஊ": "u", "எ": "e", "ஏ": "e", "ஐ": "ai", "ஒ": "o", "ஓ": "o", "ஔ": "au",
    "க": "k", "ங": "ng", "ச": "ch", "ஜ": "j", "ஞ": "ny", "ட": "t", "ண": "n", "த": "t", "ந": "n", "ன": "n",
    "ப": "p", "ம": "m", "ய": "y", "ர": "r", "ற": "r", "ல": "l", "ள": "l", "ழ": "zh", "வ": "v", "ஷ": "sh", "ஸ": "s", "ஹ": "h",
    "ா": "a", "ி": "i", "ீ": "i", "ு": "u", "ூ": "u", "ெ": "e", "ே": "e", "ை": "ai", "ொ": "o", "ோ": "o", "ௌ": "au", "்": "",
    "א": "a", "ב": "b", "ג": "g", "ד": "d", "ה": "h", "ו": "v", "ז": "z", "ח": "ch", "ט": "t", "י": "y",
    "כ": "k", "ך": "k", "ל": "l", "מ": "m", "ם": "m", "נ": "n", "ן": "n", "ס": "s", "ע": "a",
    "פ": "p", "ף": "f", "צ": "ts", "ץ": "ts", "ק": "k", "ר": "r", "ש": "sh", "ת": "t",
    "ա": "a", "բ": "b", "գ": "g", "դ": "d", "ե": "e", "զ": "z", "է": "e", "ը": "y", "թ": "t", "ժ": "zh",
    "ի": "i", "լ": "l", "խ": "kh", "ծ": "ts", "կ": "k", "հ": "h", "ձ": "dz", "ղ": "gh", "ճ": "ch", "մ": "m",
    "յ": "y", "ն": "n", "շ": "sh", "ո": "o", "չ": "ch", "պ": "p", "ջ": "j", "ռ": "r", "ս": "s", "վ": "v",
    "տ": "t", "ր": "r", "ց": "ts", "ւ": "v", "փ": "p", "ք": "k", "և": "ev", "օ": "o", "ֆ": "f",
    "ა": "a", "ბ": "b", "გ": "g", "დ": "d", "ე": "e", "ვ": "v", "ზ": "z", "თ": "t", "ი": "i", "კ": "k",
    "ლ": "l", "მ": "m", "ნ": "n", "ო": "o", "პ": "p", "ჟ": "zh", "რ": "r", "ს": "s", "ტ": "t", "უ": "u",
    "ფ": "p", "ქ": "k", "ღ": "gh", "ყ": "q", "შ": "sh", "ჩ": "ch", "ც": "ts", "ძ": "dz", "წ": "ts",
    "ჭ": "ch", "ხ": "kh", "ჯ": "j", "ჰ": "h",
})

_GED_GEEZ_STARTS = {
    0x1200: "h", 0x1208: "l", 0x1210: "h", 0x1218: "m", 0x1220: "s", 0x1228: "r",
    0x1230: "s", 0x1238: "sh", 0x1240: "q", 0x1250: "q", 0x1260: "b", 0x1268: "v",
    0x1270: "t", 0x1278: "ch", 0x1280: "h", 0x1290: "n", 0x1298: "ny", 0x12A0: "a",
    0x12A8: "k", 0x12B8: "k", 0x12C8: "w", 0x12D0: "a", 0x12D8: "z", 0x12E0: "zh",
    0x12E8: "y", 0x12F0: "d", 0x1300: "j", 0x1308: "g", 0x1320: "t", 0x1328: "ch",
    0x1330: "p", 0x1338: "ts", 0x1340: "ts", 0x1348: "f", 0x1350: "p",
}
_GED_GEEZ_VOW = ("e", "u", "i", "a", "e", "", "o", "wa")


def _slugify(name: str, fallback: str = "person") -> str:
    raw = (name or "").casefold()
    if any(0x1200 <= ord(c) <= 0x135A for c in raw):
        out_g = []
        for c in raw:
            o = ord(c)
            base = _GED_GEEZ_STARTS.get(o & ~7) if 0x1200 <= o <= 0x135A else None
            if base is not None:
                out_g.append(base if (base == "a" and (o & 7) in (0, 3)) else base + _GED_GEEZ_VOW[o & 7])
            else:
                out_g.append(c)
        raw = "".join(out_g)
    pre = raw.translate(_GED_SLUG_PRE).replace("\u02bb", "").replace("\u02bc", "")
    decomposed = "".join(
        c for c in unicodedata.normalize("NFKD", pre)
        if not (
            (0x0300 <= ord(c) <= 0x036F)
            or (0x0591 <= ord(c) <= 0x05C7)
            or (0x064B <= ord(c) <= 0x065F)
            or ord(c) == 0x0670
        )
    )
    ascii_s = decomposed.translate(_GED_SLUG_EXTRA).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_s).strip("_")
    return slug or fallback


def _quay_to_confidence(quay_raw: str) -> str:
    q = (quay_raw or "").strip()
    if q == "3":
        return "confirmed"
    if q in ("1", "2"):
        return "probable"
    if q == "0":
        return "unproven"
    return "confirmed"


def _status_from_text_or_quay(text: str, quay_raw: str = "") -> str:
    low = (text or "").lower()
    if "unproven" in low or "speculative" in low:
        return "unproven"
    if "probable" in low:
        return "probable"
    if quay_raw:
        return _quay_to_confidence(quay_raw)
    return "confirmed"


def _clean_ged_name(raw_name: str) -> tuple[str, str, str]:
    """Return (display_name, given, surname) from GEDCOM NAME value."""
    s = re.sub(r"\s+", " ", (raw_name or "").strip())
    if not s:
        return "Unknown", "Unknown", ""
    m = re.search(r"/([^/]*)/", s)
    surname = m.group(1).strip() if m else ""
    clean = re.sub(r"\s+", " ", s.replace("/", " ")).strip()
    if not clean:
        clean = "Unknown"
    given = re.sub(r"\s+", " ", s[: m.start()] + " " + s[m.end() :]).strip() if m else clean
    return clean, given, surname


def import_gedcom(
    ged_path: pathlib.Path,
    out_dir: pathlib.Path,
    *,
    title: str | None = None,
    living_cutoff: int | None = None,
    redact_living_places: bool = False,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Import a GEDCOM 5.5.1 / 7.0 file into starter people.json, sources.json, and site.json."""
    ged_path = pathlib.Path(ged_path).resolve()
    out_dir = pathlib.Path(out_dir).resolve()
    if not ged_path.is_file():
        raise FileNotFoundError(f"GEDCOM file not found: {ged_path}")

    existing_targets = [out_dir / fn for fn in ("people.json", "sources.json") if (out_dir / fn).exists()]
    if existing_targets and not overwrite:
        raise FileExistsError(
            f"Refusing to overwrite existing {', '.join(p.name for p in existing_targets)} in {out_dir} (pass --overwrite)"
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    _, existing_rules = load_site_and_rules(out_dir)
    if living_cutoff is None:
        living_cutoff = int(existing_rules.get("living_cutoff_year", 1917))
    rules = dict(existing_rules)
    rules["living_cutoff_year"] = living_cutoff

    raw_bytes = ged_path.read_bytes()
    ged_text, detected_enc = decode_gedcom_bytes(raw_bytes)
    records, custom_tags = parse_gedcom_tree(ged_text)

    head_rec = next((r for r in records if r["tag"] == "HEAD"), None)
    head_title = ""
    if head_rec:
        sour_n = next((c for c in head_rec["children"] if c["tag"] == "SOUR"), None)
        if sour_n:
            head_title = _node_val(sour_n, "NAME").strip()

    note_records: dict[str, str] = {
        r["xref"]: r["value"] for r in records if r["tag"] == "NOTE" and r["xref"]
    }

    # 1. Sources
    sources: dict[str, dict[str, Any]] = {}
    sour_xref_to_sid: dict[str, str] = {}
    used_sids: set[str] = set()
    for r in records:
        if r["tag"] != "SOUR":
            continue
        titl = _node_val(r, "TITL").strip() or _node_val(r, "ABBR").strip() or r["value"].strip() or "GEDCOM source"
        base_sid = "src_" + _slugify(r["xref"].strip("@") or titl, "source")
        sid = base_sid
        suffix = 2
        while sid in used_sids:
            sid = f"{base_sid}_{suffix}"
            suffix += 1
        used_sids.add(sid)
        entry: dict[str, Any] = {"title": titl}
        url = ""
        for utag in ("WWW", "URL", "_URL", "PUBL"):
            cand = _node_val(r, utag).strip()
            if cand.startswith(("http://", "https://")):
                url = cand
                break
        if url:
            entry["url"] = url
        sources[sid] = entry
        if r["xref"]:
            sour_xref_to_sid[r["xref"]] = sid

    default_sid = "src_gedcom_import"
    if not sources:
        sources[default_sid] = {"title": f"Imported from {ged_path.name}"}

    def _ensure_default_source() -> str:
        if default_sid not in sources:
            sources[default_sid] = {"title": f"Imported from {ged_path.name}"}
        return default_sid

    # 2. Individuals (first pass: deterministic IDs and raw parsed fields)
    indi_recs = [r for r in records if r["tag"] == "INDI"]
    xref_to_pid: dict[str, str] = {}
    used_pids: set[str] = set()
    raw_indis: dict[str, dict[str, Any]] = {}

    for idx, rec in enumerate(indi_recs, 1):
        name_nodes = _node_children(rec, "NAME")
        primary_name_node = name_nodes[0] if name_nodes else None
        raw_name_val = primary_name_node["value"] if primary_name_node else "Unknown"
        full_name, given, surname = _clean_ged_name(raw_name_val)
        if primary_name_node:
            g_tag = _node_val(primary_name_node, "GIVN").strip()
            s_tag = _node_val(primary_name_node, "SURN").strip()
            if g_tag:
                given = g_tag
            if s_tag:
                surname = s_tag

        base_pid = _slugify(full_name, f"person_{idx}")
        pid = base_pid
        c = 2
        while pid in used_pids:
            pid = f"{base_pid}_{c}"
            c += 1
        used_pids.add(pid)
        xref = rec["xref"] or f"@__ANON_{idx}@"
        xref_to_pid[xref] = pid

        aka_list: list[dict[str, str]] = []
        for nn in name_nodes[1:]:
            aka_name, _, _ = _clean_ged_name(nn["value"])
            where = _resolve_note(_node_val(nn, "NOTE"), note_records).strip() or _node_val(nn, "TYPE").strip() or "GEDCOM"
            if aka_name and aka_name != full_name:
                aka_list.append({"name": aka_name, "where": where})

        sex_raw = _node_val(rec, "SEX").strip().upper()
        sex = "m" if sex_raw == "M" else ("f" if sex_raw == "F" else None)

        birt_nodes = _node_children(rec, "BIRT")
        raw_birt_date = _node_val(birt_nodes[0], "DATE").strip() if birt_nodes else ""
        birt_date = gedcom_date_to_engine(raw_birt_date)
        birt_place = _node_val(birt_nodes[0], "PLAC").strip() if birt_nodes else ""
        if not birt_date:
            for alt_tag in ("CHR", "BAPM"):
                alt_nodes = _node_children(rec, alt_tag)
                if alt_nodes:
                    alt_d = gedcom_date_to_engine(_node_val(alt_nodes[0], "DATE").strip())
                    if alt_d:
                        birt_date = alt_d if alt_d.startswith("c. ") else f"c. {alt_d}"
                    if not birt_place:
                        birt_place = _node_val(alt_nodes[0], "PLAC").strip()
                    break

        deat_nodes = _node_children(rec, "DEAT")
        has_deat = bool(deat_nodes)
        deat_date = gedcom_date_to_engine(_node_val(deat_nodes[0], "DATE").strip()) if deat_nodes else ""
        deat_place = _node_val(deat_nodes[0], "PLAC").strip() if deat_nodes else ""
        if has_deat and not deat_date:
            val_d = (deat_nodes[0].get("value") or "").strip().upper()
            if val_d == "Y" or deat_place or has_deat:
                deat_date = "unknown"

        buri_nodes = _node_children(rec, "BURI")
        has_buri = bool(buri_nodes)
        buri_place = _node_val(buri_nodes[0], "PLAC").strip() if buri_nodes else ""

        p_sids: list[str] = []
        for s_ref in _node_children(rec, "SOUR"):
            sx = s_ref["value"].strip()
            if sx in sour_xref_to_sid and sour_xref_to_sid[sx] not in p_sids:
                p_sids.append(sour_xref_to_sid[sx])

        notes: list[str] = []
        for n_node in _node_children(rec, "NOTE"):
            nv = _resolve_note(n_node["value"], note_records).strip()
            if nv and nv not in notes:
                notes.append(nv)

        raw_careers: list[dict[str, Any]] = []
        for occ_node in _node_children(rec, "OCCU"):
            ov = occ_node["value"].strip()
            if not ov:
                continue
            role, org = ov, ""
            if " — " in ov:
                role, org = [x.strip() for x in ov.split(" — ", 1)]
            c_dt = gedcom_date_to_engine(_node_val(occ_node, "DATE").strip())
            c_pl = _node_val(occ_node, "PLAC").strip()
            c_sum = _resolve_note(_node_val(occ_node, "NOTE"), note_records).strip()
            c_srefs = _node_children(occ_node, "SOUR")
            c_sid = ""
            c_quay = ""
            if c_srefs:
                sx = c_srefs[0]["value"].strip()
                if sx in sour_xref_to_sid:
                    c_sid = sour_xref_to_sid[sx]
                c_quay = _node_val(c_srefs[0], "QUAY").strip()
            item: dict[str, Any] = {
                "role": role,
                "confidence": _quay_to_confidence(c_quay),
                "source": c_sid or (p_sids[0] if p_sids else ""),
            }
            if org:
                item["org"] = org
            if c_dt:
                item["years"] = c_dt
            if c_pl:
                item["place"] = c_pl
            if c_sum:
                item["summary"] = c_sum
            raw_careers.append(item)

        raw_edu: list[dict[str, Any]] = []
        for edu_node in _node_children(rec, "EDUC"):
            ev_s = edu_node["value"].strip()
            if not ev_s:
                continue
            school, prog = ev_s, ""
            if " — " in ev_s:
                school, prog = [x.strip() for x in ev_s.split(" — ", 1)]
            e_dt = gedcom_date_to_engine(_node_val(edu_node, "DATE").strip())
            e_pl = _node_val(edu_node, "PLAC").strip()
            e_sum = _resolve_note(_node_val(edu_node, "NOTE"), note_records).strip()
            e_srefs = _node_children(edu_node, "SOUR")
            e_sid = ""
            e_quay = ""
            if e_srefs:
                sx = e_srefs[0]["value"].strip()
                if sx in sour_xref_to_sid:
                    e_sid = sour_xref_to_sid[sx]
                e_quay = _node_val(e_srefs[0], "QUAY").strip()
            item = {
                "school": school,
                "confidence": _quay_to_confidence(e_quay),
                "source": e_sid or (p_sids[0] if p_sids else ""),
            }
            if prog:
                item["program"] = prog
            if e_dt:
                item["years"] = e_dt
            if e_pl:
                item["place"] = e_pl
            if e_sum:
                item["summary"] = e_sum
            raw_edu.append(item)

        raw_evs: list[dict[str, str]] = []
        for r_node in _node_children(rec, "RESI"):
            r_dt = gedcom_date_to_engine(_node_val(r_node, "DATE").strip())
            r_pl = _node_val(r_node, "PLAC").strip()
            if r_dt or r_pl:
                ev_d: dict[str, str] = {"type": "Residence"}
                if r_dt:
                    ev_d["date"] = r_dt
                if r_pl:
                    ev_d["place"] = r_pl
                raw_evs.append(ev_d)
        for ev_node in _node_children(rec, "EVEN"):
            et = _node_val(ev_node, "TYPE").strip() or ev_node["value"].strip() or "Event"
            e_dt = gedcom_date_to_engine(_node_val(ev_node, "DATE").strip())
            e_pl = _node_val(ev_node, "PLAC").strip()
            if e_dt or e_pl:
                ev_d = {"type": et}
                if e_dt:
                    ev_d["date"] = e_dt
                if e_pl:
                    ev_d["place"] = e_pl
                raw_evs.append(ev_d)

        # Track explicit privacy/living flags (GEDCOM RESN, Legacy/Ancestris _PRIV/_PRIVATE, Family Historian _FLGS/__PRIVATE/__LIVING)
        explicit_private = False
        for r_node in _node_children(rec, "RESN"):
            r_toks = {t.strip().lower() for t in re.split(r"[,\s]+", str(r_node.get("value") or "")) if t.strip()}
            if r_toks & {"confidential", "privacy", "locked"}:
                explicit_private = True
                break
        if not explicit_private:
            for ptag in ("_PRIV", "_PRIVATE", "LIVING", "_LIVING"):
                for p_node in _node_children(rec, ptag):
                    pv = str(p_node.get("value") or "").strip().upper()
                    if pv not in ("N", "NO", "0", "FALSE"):
                        explicit_private = True
                        break
                if explicit_private:
                    break
        if not explicit_private:
            for flg_node in _node_children(rec, "_FLGS"):
                for ch in flg_node.get("children") or ():
                    if ch.get("tag") in ("__PRIVATE", "__LIVING"):
                        fv = str(ch.get("value") or "").strip().upper()
                        if fv not in ("N", "NO", "0", "FALSE"):
                            explicit_private = True
                            break
                if explicit_private:
                    break

        # Track FAMC notes/statuses on INDI for parent link confidence
        famc_status: dict[str, str] = {}
        for fc in _node_children(rec, "FAMC"):
            fx = fc["value"].strip()
            fn = _resolve_note(_node_val(fc, "NOTE"), note_records)
            fq = _node_val(fc, "QUAY").strip()
            st = _status_from_text_or_quay(fn, fq)
            if fx:
                famc_status[fx] = st

        raw_indis[pid] = {
            "id": pid,
            "xref": xref,
            "name": full_name,
            "given": given,
            "surname": surname,
            "sex": sex,
            "explicit_private": explicit_private,
            "raw_birt_date": raw_birt_date,
            "birt_date": birt_date,
            "birt_place": birt_place,
            "has_deat": has_deat,
            "deat_date": deat_date,
            "deat_place": deat_place,
            "has_buri": has_buri,
            "buri_place": buri_place,
            "aka": aka_list,
            "notes": notes,
            "careers": raw_careers,
            "education": raw_edu,
            "evs": raw_evs,
            "sources": p_sids,
            "famc_status": famc_status,
            "parents": [],
            "spouses": [],
            "children": [],
            "marr_evs": [],
        }

    # 3. Families (parent links, reciprocal spouse links, marriage events)
    fam_recs = [r for r in records if r["tag"] == "FAM"]
    for fam in fam_recs:
        fx = fam["xref"]
        husb_x = _node_val(fam, "HUSB").strip()
        wife_x = _node_val(fam, "WIFE").strip()
        husb_pid = xref_to_pid.get(husb_x)
        wife_pid = xref_to_pid.get(wife_x)
        divorced = bool(_node_children(fam, "DIV"))

        fam_notes = " ".join(_resolve_note(n["value"], note_records) for n in _node_children(fam, "NOTE"))
        sp_status = _status_from_text_or_quay(fam_notes)

        marr_nodes = _node_children(fam, "MARR")
        marr_date = gedcom_date_to_engine(_node_val(marr_nodes[0], "DATE").strip()) if marr_nodes else ""
        marr_place = _node_val(marr_nodes[0], "PLAC").strip() if marr_nodes else ""

        if husb_pid and wife_pid and husb_pid != wife_pid:
            for a, b in ((husb_pid, wife_pid), (wife_pid, husb_pid)):
                if not any(s["id"] == b for s in raw_indis[a]["spouses"]):
                    sp_entry: dict[str, Any] = {"id": b, "status": sp_status}
                    if divorced:
                        sp_entry["divorced"] = True
                    if marr_date:
                        sp_entry["date"] = marr_date
                    raw_indis[a]["spouses"].append(sp_entry)
                if marr_date or marr_place:
                    mev: dict[str, str] = {"type": "Marriage", "spouse_id": b}
                    if marr_date:
                        mev["date"] = marr_date
                    if marr_place:
                        mev["place"] = marr_place
                    raw_indis[a]["marr_evs"].append(mev)

        parent_pids = [p for p in (husb_pid, wife_pid) if p]
        chil_xrefs = [c["value"].strip() for c in _node_children(fam, "CHIL") if c["value"].strip()]
        for cx in chil_xrefs:
            cpid = xref_to_pid.get(cx)
            if not cpid:
                continue
            ch_st = raw_indis[cpid]["famc_status"].get(fx, "confirmed")
            if ch_st == "confirmed" and "parent-child" in fam_notes.lower():
                ch_st = _status_from_text_or_quay(fam_notes)
            for ppid in parent_pids:
                if ppid == cpid:
                    continue
                if not any(pr["id"] == ppid for pr in raw_indis[cpid]["parents"]):
                    raw_indis[cpid]["parents"].append({"id": ppid, "status": ch_st})
                if cpid not in raw_indis[ppid]["children"]:
                    raw_indis[ppid]["children"].append(cpid)

    # 4. Generation assignment via cycle-safe BFS from leaf descendants
    gen_map: dict[str, int] = {}
    all_pids = list(raw_indis.keys())
    leaves = [pid for pid in all_pids if not raw_indis[pid]["children"]]
    if not leaves and all_pids:
        leaves = [all_pids[0]]

    for start in leaves + all_pids:
        if start in gen_map:
            continue
        gen_map[start] = 0
        q: deque[str] = deque([start])
        while q:
            u = q.popleft()
            ug = gen_map[u]
            for pr in raw_indis[u]["parents"]:
                v = pr["id"]
                if v not in gen_map:
                    gen_map[v] = ug + 1
                    q.append(v)
            for v in raw_indis[u]["children"]:
                if v not in gen_map:
                    gen_map[v] = ug - 1
                    q.append(v)
            for sp in raw_indis[u]["spouses"]:
                v = sp["id"]
                if v not in gen_map:
                    gen_map[v] = ug
                    q.append(v)

    if gen_map:
        min_g = min(gen_map.values())
        if min_g != 0:
            for pid in gen_map:
                gen_map[pid] -= min_g

    # 5. Living & under-13 classification (fail-closed on explicit privacy flags & ambiguous/non-Gregorian birth dates)
    clearly_deceased: set[str] = set()
    pre_cutoff_anchors: set[str] = set()
    explicit_private_pids: set[str] = {pid for pid, rd in raw_indis.items() if rd.get("explicit_private")}
    for pid, rd in raw_indis.items():
        if pid in explicit_private_pids:
            continue
        ambig_birt = is_fail_closed_date_ambiguous(rd["raw_birt_date"]) or is_fail_closed_date_ambiguous(rd["birt_date"])
        by = None if ambig_birt else extract_year(rd["birt_date"])
        dy = extract_year(rd["deat_date"])
        if rd["has_deat"] or rd["has_buri"]:
            clearly_deceased.add(pid)
            if (by is not None and by < living_cutoff) or (dy is not None and dy < living_cutoff):
                pre_cutoff_anchors.add(pid)
        elif by is not None and by < living_cutoff:
            clearly_deceased.add(pid)
            pre_cutoff_anchors.add(pid)

    # Ancestors of anyone clearly deceased/born before cutoff are also deceased (unless explicitly flagged private)
    anc_q: deque[str] = deque(pre_cutoff_anchors)
    seen_anc: set[str] = set(pre_cutoff_anchors)
    while anc_q:
        u = anc_q.popleft()
        for pr in raw_indis[u]["parents"]:
            v = pr["id"]
            if v not in explicit_private_pids:
                clearly_deceased.add(v)
            if v not in seen_anc:
                seen_anc.add(v)
                anc_q.append(v)

    today_year = datetime.date.today().year
    living_pids: set[str] = set(explicit_private_pids)
    for pid, rd in raw_indis.items():
        if pid in clearly_deceased or pid in living_pids:
            continue
        ambig_birt = is_fail_closed_date_ambiguous(rd["raw_birt_date"]) or is_fail_closed_date_ambiguous(rd["birt_date"])
        if ambig_birt:
            living_pids.add(pid)
            continue
        by = extract_year(rd["birt_date"])
        g = gen_map.get(pid, 99)
        if (by is not None and by >= living_cutoff) or g <= int(rules.get("living_max_gen", 3)):
            living_pids.add(pid)

    under13_pids: set[str] = set()
    for pid in living_pids:
        rd = raw_indis[pid]
        ambig_birt = is_fail_closed_date_ambiguous(rd["raw_birt_date"]) or is_fail_closed_date_ambiguous(rd["birt_date"])
        by = None if ambig_birt else extract_year(rd["birt_date"])
        if by is not None:
            if today_year - by <= 13:
                under13_pids.add(pid)
        else:
            has_living_parent = any(pr["id"] in living_pids for pr in rd["parents"])
            if (
                gen_map.get(pid, 1) == 0
                and has_living_parent
                and not rd["spouses"]
                and not rd["children"]
            ):
                under13_pids.add(pid)

    # Scrub any living or explicitly-private person's name embedded inside a deceased relative's NAME / AKA fields
    all_protected_names: list[str] = [
        raw_indis[lpid]["name"]
        for lpid in (living_pids | under13_pids | explicit_private_pids)
        if raw_indis[lpid].get("name")
    ]
    if all_protected_names:
        for pid, rd in raw_indis.items():
            if pid in living_pids or pid in under13_pids or pid in explicit_private_pids:
                continue
            orig_nm = rd["name"]
            cleaned_nm = scrub_living_names_from_text(orig_nm, all_protected_names, own_name=orig_nm)
            if cleaned_nm != orig_nm:
                rd["name"] = cleaned_nm or "Unknown"
                if rd["given"]:
                    rd["given"] = scrub_living_names_from_text(rd["given"], all_protected_names, own_name=orig_nm)
                if rd["surname"]:
                    rd["surname"] = scrub_living_names_from_text(rd["surname"], all_protected_names, own_name=orig_nm)
            if rd["aka"]:
                clean_aka: list[dict[str, str]] = []
                for ak in rd["aka"]:
                    ak_nm = scrub_living_names_from_text(ak.get("name", ""), all_protected_names, own_name=orig_nm)
                    if ak_nm and ak_nm != rd["name"]:
                        clean_aka.append({"name": ak_nm, "where": ak.get("where", "GEDCOM")})
                rd["aka"] = clean_aka

    # 6. Build people.json records respecting privacy contracts
    people_out: list[dict[str, Any]] = []
    living_dob_trimmed = 0

    def _sanitize_living_career_or_edu(item: dict[str, Any], primary_key: str, pid: str) -> dict[str, Any] | None:
        cleaned = dict(item)
        if not cleaned.get("source"):
            cleaned["source"] = _ensure_default_source()
        if cleaned.get("confidence") not in CONFIDENCE_VALUES:
            cleaned["confidence"] = "confirmed"
        # Redact place
        raw_pl = str(cleaned.pop("place", "") or "").strip()
        if raw_pl:
            red_pl = living_place(raw_pl, rules)
            if red_pl and not validate_living_career_place(red_pl, rules) and "," in red_pl:
                ctry = red_pl.split(",")[-1].strip()
                red_pl = ctry if validate_living_career_place(ctry, rules) else ""
            if red_pl and validate_living_career_place(red_pl, rules) and not check_living_pii_text(red_pl, pid, rules):
                cleaned["place"] = red_pl
        # Scrub dates / PII in text fields
        for k in (primary_key, "org", "program", "summary"):
            if k in cleaned and cleaned[k]:
                val = _state_only_text(_scrub_year_only(str(cleaned[k])), rules)
                if _has_exact_dob(val) or check_living_pii_text(val, f"{pid}.{k}", rules):
                    if k == primary_key:
                        return None
                    cleaned.pop(k, None)
                else:
                    cleaned[k] = val
        if "years" in cleaned and cleaned["years"]:
            y_only = engine_date_to_gedcom(str(cleaned["years"]), year_only=True)
            if y_only:
                cleaned["years"] = y_only
            else:
                cleaned.pop("years", None)
        return cleaned

    for pid in all_pids:
        rd = raw_indis[pid]
        p_sids = list(rd["sources"])
        if not p_sids:
            p_sids = [_ensure_default_source()]

        p_obj: dict[str, Any] = {
            "id": pid,
            "name": rd["name"],
            "gen": gen_map.get(pid, 0),
        }

        if pid in under13_pids:
            p_obj["living"] = True
            p_obj["under13"] = True
            if rd["parents"]:
                p_obj["parents"] = rd["parents"]
            if rd["spouses"]:
                p_obj["spouses"] = [{"id": s["id"], "status": s["status"]} for s in rd["spouses"]]
            p_obj["sources"] = p_sids
            people_out.append(p_obj)
            continue

        if rd["sex"]:
            p_obj["sex"] = rd["sex"]

        is_lv = pid in living_pids
        if is_lv:
            p_obj["living"] = True
            if pid in explicit_private_pids:
                p_obj["private"] = True
            ambig_birt = is_fail_closed_date_ambiguous(rd["raw_birt_date"]) or is_fail_closed_date_ambiguous(rd["birt_date"])
            by = None if ambig_birt else extract_year(rd["birt_date"])
            if by is not None:
                p_obj["born"] = str(by)
                if rd["birt_date"].strip() != str(by):
                    living_dob_trimmed += 1
                if today_year - by > 13 and gen_map.get(pid, 1) <= 0:
                    p_obj["adult"] = True
            else:
                # Living adult without birth year in gen <= 0 (had spouse/children/etc.)
                if gen_map.get(pid, 1) <= 0:
                    p_obj["adult"] = True

            if rd["birt_place"]:
                bp_val = living_place(rd["birt_place"], rules) if redact_living_places else rd["birt_place"]
                if bp_val:
                    p_obj["birthplace"] = bp_val
        else:
            p_obj["living"] = False
            if rd["birt_date"]:
                p_obj["born"] = rd["birt_date"]
            if rd["birt_place"]:
                p_obj["birthplace"] = rd["birt_place"]
            # Always set died on clearly deceased people so privacy_rules.is_living_privacy()
            # never conservatively redacts undated DEAT Y / BURI ancestors at gen <= 3.
            p_obj["died"] = rd["deat_date"] or "deceased"
            if rd["deat_place"]:
                p_obj["deathplace"] = rd["deat_place"]
            if rd["buri_place"]:
                p_obj["buried"] = rd["buri_place"]
            if rd["aka"]:
                p_obj["other_names"] = rd["aka"]

        if rd["parents"]:
            p_obj["parents"] = rd["parents"]
        if rd["spouses"]:
            if is_lv:
                sp_list = []
                for s in rd["spouses"]:
                    se: dict[str, Any] = {"id": s["id"], "status": s["status"]}
                    if s.get("divorced"):
                        se["divorced"] = True
                    sp_list.append(se)
                p_obj["spouses"] = sp_list
            else:
                p_obj["spouses"] = rd["spouses"]

        # Careers & Education
        careers_clean: list[dict[str, Any]] = []
        for c in rd["careers"]:
            if not c.get("source"):
                c["source"] = _ensure_default_source()
            if is_lv:
                sc = _sanitize_living_career_or_edu(c, "role", pid)
                if sc:
                    careers_clean.append(sc)
            else:
                careers_clean.append(c)
        if careers_clean:
            p_obj["careers"] = careers_clean

        edu_clean: list[dict[str, Any]] = []
        for ed in rd["education"]:
            if not ed.get("source"):
                ed["source"] = _ensure_default_source()
            if is_lv:
                se = _sanitize_living_career_or_edu(ed, "school", pid)
                if se:
                    edu_clean.append(se)
            else:
                edu_clean.append(ed)
        if edu_clean:
            p_obj["education"] = edu_clean

        if not is_lv:
            evs = list(rd["evs"])
            for mev in rd["marr_evs"]:
                if mev not in evs:
                    evs.append(mev)
            if evs:
                p_obj["ev"] = evs
            if rd["notes"]:
                p_obj["notes"] = rd["notes"]
        else:
            # Scrub any living notes so exact DOBs / PII are never imported
            safe_notes = []
            for ns in rd["notes"]:
                sn = _state_only_text(_scrub_year_only(ns), rules)
                if sn and not _has_exact_dob(sn) and not check_living_pii_text(sn, pid, rules):
                    safe_notes.append(sn)
            if safe_notes:
                p_obj["notes"] = safe_notes

        # Ensure p_obj["sources"] includes any source referenced by careers/education
        for item in careers_clean + edu_clean:
            if item.get("source") and item["source"] not in p_sids:
                p_sids.append(item["source"])
        p_obj["sources"] = p_sids
        people_out.append(p_obj)

    # 7. site.json
    min_gen = min((p["gen"] for p in people_out), default=0)
    focal = [p["id"] for p in people_out if p["gen"] == min_gen and not p.get("under13")]
    if not focal:
        focal = [p["id"] for p in people_out if p["gen"] == min_gen]
    site_out: dict[str, Any] = {
        "title": title or head_title or f"Imported Tree ({ged_path.stem})",
        "root_ids": focal[:4],
        "languages": ["en"],
    }

    (out_dir / "people.json").write_text(json.dumps(people_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "site.json").write_text(json.dumps(site_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "documents").mkdir(parents=True, exist_ok=True)
    ledger_path = out_dir / "research_ledger.json"
    if not ledger_path.exists():
        ledger_out = {
            "description": f"Research ledger for {site_out['title']}.",
            "updated": datetime.date.today().isoformat(),
            "exhausted_searches": [],
            "negative_archives": [],
            "ruled_out": [],
            "spelling_variants": {},
            "checked_news_careers": {},
        }
        ledger_path.write_text(json.dumps(ledger_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    gitignore_path = out_dir / ".gitignore"
    if not gitignore_path.exists():
        gitignore_path.write_text(
            "# Family Tree Engine generated / local artifacts\n__pycache__/\n*.pyc\nresearch.db\n.env*\npublic/\n",
            encoding="utf-8",
        )

    # 8. Post-import diagnostics (geocoding gaps + bio/chronology warnings)
    gc = Geocoder(out_dir, rules)
    geo_gaps = audit_birthplaces(out_dir, rules, gc)
    bio_errs, bio_warns, bio_infos = check_bio_and_chronology(people_out, site_out, rules)

    return {
        "encoding": detected_enc,
        "people_count": len(people_out),
        "families_count": len(fam_recs),
        "sources_count": len(sources),
        "living_count": len(living_pids) - len(under13_pids),
        "under13_count": len(under13_pids),
        "deceased_count": len(people_out) - len(living_pids),
        "living_dob_trimmed": living_dob_trimmed,
        "custom_tags": dict(sorted(custom_tags.items())),
        "geo_gaps": geo_gaps,
        "bio_errors": bio_errs,
        "bio_warnings": bio_warns,
        "bio_infos": bio_infos,
    }


def _print_import_summary(summary: dict[str, Any], out_dir: pathlib.Path) -> None:
    print(f"Imported GEDCOM ({summary['encoding']}) -> {out_dir}")
    print(
        f"  People: {summary['people_count']} "
        f"(deceased: {summary['deceased_count']}, living adults: {summary['living_count']}, under-13: {summary['under13_count']})"
    )
    print(f"  Families: {summary['families_count']}  Sources: {summary['sources_count']}")
    print(f"  Living DOBs trimmed to year-only: {summary['living_dob_trimmed']}")
    if summary["custom_tags"]:
        tags_str = ", ".join(f"{k} ({v})" for k, v in summary["custom_tags"].items())
        print(f"  Unmapped/custom tags: {tags_str}")
    else:
        print("  Unmapped/custom tags: none")
    if summary["geo_gaps"]:
        print(f"  Geocoding gaps ({len(summary['geo_gaps'])}):")
        for g in summary["geo_gaps"][:10]:
            print(f"    - {g}")
    else:
        print("  Geocoding gaps: 0")
    if summary["bio_errors"] or summary["bio_warnings"]:
        print(f"  Chronology diagnostics (errors={len(summary['bio_errors'])}, warnings={len(summary['bio_warnings'])}):")
        for e in summary["bio_errors"][:10]:
            print(f"    [ERROR] {e}")
        for w in summary["bio_warnings"][:10]:
            print(f"    [WARN]  {w}")
    else:
        print("  Chronology warnings: 0")
    for info in summary["bio_infos"][:5]:
        print(f"    {info}")
    print("Next: build and open your interactive explorer:")
    print(f"  python3 engine/sync.py --data {out_dir} --out {out_dir} --geocode && open {out_dir / 'explorer.html'}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Privacy-safe GEDCOM 5.5.1 / 7.0 import & export for family-tree-engine.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    ap_exp = sub.add_parser("export", help="Export people.json + sources.json to a privacy-safe GEDCOM file.")
    ap_exp.add_argument("--data", default=".", help="Directory containing people.json, sources.json, etc.")
    ap_exp.add_argument("--out", required=True, help="Output .ged file path")
    ap_exp.add_argument("--format", choices=("7.0", "5.5.1"), default="7.0", help="GEDCOM version (default: 7.0)")
    ap_exp.add_argument("--omit-under13", action="store_true", help="Omit under-13 individuals completely")
    ap_exp.add_argument("--no-verify-privacy", action="store_true", help="Skip pre-write integrity_html.verify_gedcom_privacy gate")

    ap_imp = sub.add_parser("import", help="Import a GEDCOM 5.5.1 / 7.0 file into starter JSON files.")
    ap_imp.add_argument("ged_file", help="Input .ged file path")
    ap_imp.add_argument("--out", required=True, help="Output directory for people.json, sources.json, site.json")
    ap_imp.add_argument("--title", default=None, help="Site title override for site.json")
    ap_imp.add_argument("--living-cutoff", type=int, default=None, help="Birth-year cutoff for living heuristic (default: 1917)")
    ap_imp.add_argument("--redact-living-places", action="store_true", help="Trim living birthplaces to State/Region, Country on import")
    ap_imp.add_argument("--overwrite", action="store_true", help="Allow overwriting existing people.json/sources.json in --out")

    args = ap.parse_args(argv)
    if args.cmd == "export":
        data_dir = pathlib.Path(args.data).resolve()
        out_path = pathlib.Path(args.out).resolve()
        ged_text, people, sources, rules = export_gedcom(
            data_dir,
            fmt=args.format,
            omit_under13=args.omit_under13,
        )
        if not args.no_verify_privacy:
            errs = verify_gedcom_privacy(ged_text, people, sources, rules, label=out_path.name)
            if errs:
                print("ERROR: GEDCOM export failed privacy verification; refusing to write output:", file=sys.stderr)
                for err in errs:
                    print(f"  - {err}", file=sys.stderr)
                return 1
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(ged_text, encoding="utf-8")
        print(f"Exported GEDCOM {args.format} ({len(ged_text.splitlines())} lines) -> {out_path}")
        return 0

    if args.cmd == "import":
        try:
            summary = import_gedcom(
                pathlib.Path(args.ged_file),
                pathlib.Path(args.out),
                title=args.title,
                living_cutoff=args.living_cutoff,
                redact_living_places=args.redact_living_places,
                overwrite=args.overwrite,
            )
        except (FileNotFoundError, FileExistsError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        _print_import_summary(summary, pathlib.Path(args.out).resolve())
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
