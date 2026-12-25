"""Shared configuration and privacy validation helpers for family-tree-engine.

Loaded by build.py, explorer.py, check_integrity.py, research.py, and tests/smoke.py
so privacy rules and site metadata stay in one place with zero drift.
"""
from __future__ import annotations

import datetime
import json
import pathlib
import re
import unicodedata

CONFIDENCE_VALUES = ("confirmed", "probable", "unproven")
MONTH_RE = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b", re.I)

US_ST = {
    "AL": "Alabama", "Alabama": "Alabama", "AK": "Alaska", "Alaska": "Alaska",
    "AZ": "Arizona", "Arizona": "Arizona", "AR": "Arkansas", "Arkansas": "Arkansas",
    "CA": "California", "California": "California", "CO": "Colorado", "Colorado": "Colorado",
    "CT": "Connecticut", "Connecticut": "Connecticut", "DE": "Delaware", "Delaware": "Delaware",
    "DC": "District of Columbia", "District of Columbia": "District of Columbia",
    "FL": "Florida", "Florida": "Florida", "GA": "Georgia", "Georgia": "Georgia",
    "HI": "Hawaii", "Hawaii": "Hawaii", "ID": "Idaho", "Idaho": "Idaho",
    "IL": "Illinois", "Illinois": "Illinois", "IN": "Indiana", "Indiana": "Indiana",
    "IA": "Iowa", "Iowa": "Iowa", "KS": "Kansas", "Kansas": "Kansas",
    "KY": "Kentucky", "Kentucky": "Kentucky", "LA": "Louisiana", "Louisiana": "Louisiana",
    "ME": "Maine", "Maine": "Maine", "MD": "Maryland", "Maryland": "Maryland",
    "MA": "Massachusetts", "Massachusetts": "Massachusetts", "MI": "Michigan", "Michigan": "Michigan",
    "MN": "Minnesota", "Minnesota": "Minnesota", "MS": "Mississippi", "Mississippi": "Mississippi",
    "MO": "Missouri", "Missouri": "Missouri", "MT": "Montana", "Montana": "Montana",
    "NE": "Nebraska", "Nebraska": "Nebraska", "NV": "Nevada", "Nevada": "Nevada",
    "NH": "New Hampshire", "New Hampshire": "New Hampshire", "NJ": "New Jersey", "New Jersey": "New Jersey",
    "NM": "New Mexico", "New Mexico": "New Mexico", "NY": "New York", "New York": "New York",
    "NC": "North Carolina", "North Carolina": "North Carolina", "ND": "North Dakota", "North Dakota": "North Dakota",
    "OH": "Ohio", "Ohio": "Ohio", "OK": "Oklahoma", "Oklahoma": "Oklahoma",
    "OR": "Oregon", "Oregon": "Oregon", "PA": "Pennsylvania", "Pennsylvania": "Pennsylvania",
    "PR": "Puerto Rico", "Puerto Rico": "Puerto Rico",
    "RI": "Rhode Island", "Rhode Island": "Rhode Island", "SC": "South Carolina", "South Carolina": "South Carolina",
    "SD": "South Dakota", "South Dakota": "South Dakota", "TN": "Tennessee", "Tennessee": "Tennessee",
    "TX": "Texas", "Texas": "Texas", "UT": "Utah", "Utah": "Utah",
    "VT": "Vermont", "Vermont": "Vermont", "VA": "Virginia", "Virginia": "Virginia",
    "WA": "Washington", "Washington": "Washington", "WV": "West Virginia", "West Virginia": "West Virginia",
    "WI": "Wisconsin", "Wisconsin": "Wisconsin", "WY": "Wyoming", "Wyoming": "Wyoming",
}

US_ST_FOLD = {k.lower() for k in US_ST} | {"d.c."}
US_COUNTRIES_FOLD = {"united states", "usa", "u.s.", "u.s.a.", "united states of america"}
CA_PROVS_FOLD = {
    "alberta", "ab", "british columbia", "bc", "manitoba", "mb", "new brunswick", "nb",
    "newfoundland and labrador", "nl", "nova scotia", "ns", "ontario", "on",
    "prince edward island", "pe", "quebec", "qc", "saskatchewan", "sk",
    "northwest territories", "nt", "nunavut", "nu", "yukon", "yt",
}
UK_REGIONS_FOLD = {"england", "scotland", "wales", "northern ireland"}
BARE_COUNTRIES_FOLD = US_COUNTRIES_FOLD | {
    "venezuela", "canada", "united kingdom", "uk", "england", "scotland", "wales",
    "northern ireland", "ireland", "italy", "spain", "france", "germany", "switzerland",
    "netherlands", "portugal", "mexico", "colombia", "argentina", "chile", "brazil",
    "panama", "dominican republic", "puerto rico", "costa rica", "peru", "ecuador",
    "australia", "new zealand", "japan", "china", "india", "israel", "poland",
    "austria", "belgium", "sweden", "norway", "denmark",
}

DEFAULT_HIDDEN_PREFIXES = ("own_", "email_", "drive_")
DEFAULT_HIDDEN_TITLE_SUBS = ("(private", "private)", "family email", "google drive:")

_MON_NAMES = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
MONTH_DAY_RE = re.compile(rf"\b(?:\d{{1,2}}\s+{_MON_NAMES}\b|{_MON_NAMES}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b)", re.I)
NUMERIC_DOB_RE = re.compile(r"\b(?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])[/-](?:19|20)\d{2}\b")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+")
ZIP_RE = re.compile(r"(?<![$,.\d])\b\d{5}(?:-\d{4})?\b(?![,\d])")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)\s*|\b\d{3,4}[\s.-])\d{3,4}[\s.-]\d{4}\b|\b\d{3}-\d{4}\b")
STREET_RE = re.compile(
    r"\b\d{1,6}\s+(?:[NSEW]\.?\s+)?[A-Z0-9][A-Za-z0-9.'-]*(?:\s+[A-Z0-9][A-Za-z0-9.'-]*){0,3}\s+"
    r"(?:St(?:reet)?|Ave(?:nue)?|Rd|Road|Blvd|Boulevard|Dr(?:ive)?|Ln|Lane|Ct|Court|Pl(?:ace)?|Way|Pkwy|Parkway|Cir(?:cle)?|Ter(?:race)?|Hwy|Highway)\b\.?"
    r"|\bP\.?\s*O\.?\s*Box\s+\d+\b"
    r"|\b(?:Calle|Avenida)\s+(?:\d+|[A-Z][\w.-]+)\s*(?:#|No\.?|N°|n\.º)?\s*\d+\b",
    re.I,
)
HEALTH_RE = re.compile(
    r"\b(?:cancer(?!\s+(?:research|society|center|institute|foundation|awareness|fund)\b)|tumor|leukemia|chemotherapy|radiation therapy|"
    r"diagnosed with|diagnosis|illness|heart attack|cardiac arrest|heart failure|kidney failure|renal failure|"
    r"diabetes|diabetic|alzheimer'?s?|dementia|parkinson'?s?|epilepsy|bipolar|schizophrenia|"
    r"hospitalized|hospitalization|intensive care|icu|(?<!department of )\bsurgery\b|surgical procedure|operated on|transplant|"
    r"hospice|palliative|medical condition|health condition|health issues|health problems|chronic pain|covid-19|pneumonia|stroke survivor)\b",
    re.I,
)
_US_ST_CASE = tuple(US_ST.keys()) + ("D.C.",)
_ST_PAT = "|".join(re.escape(k) for k in sorted(_US_ST_CASE, key=len, reverse=True))
_TW_PAT = r"(?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)|St\.)(?: (?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)))*"
_CRED_PAT = r"(?:CCC-SLP|SLP|RN|LCSW|LMHC|LMSW|Ph\.?D|M\.?D|D\.?O|M\.?S|M\.?A|M\.?S\.?W|B\.?S|B\.?A|B\.?S\.?E\.?E|M\.?B\.?A|M\.?Ed|Ed\.?D|Psy\.?D|J\.?D|CPA|Esq|Jr|Sr|II|III|IV|DDS|DVM|DPT|OTR|PT|NP|PE|PA-C|FACS|FACP)"
TOWN_US_RE = re.compile(rf"\b{_TW_PAT}(?: and {_TW_PAT})*,\s*(?:{_ST_PAT})(?!\w)(?!\s*,\s*(?:{_CRED_PAT}|{_ST_PAT})(?!\w))")


def fold(text: str | None) -> str:
    if not text:
        return ""
    return "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c)).lower()


def extract_year(s: str | None) -> int | None:
    m = re.findall(r"\d{3,4}", s or "")
    return int(m[-1]) if m else None


def load_site_and_rules(data_dir: pathlib.Path) -> tuple[dict, dict]:
    site_p = data_dir / "site.json"
    rules_p = data_dir / "site_rules.json"
    site = json.loads(site_p.read_text(encoding="utf-8")) if site_p.exists() else {}
    rules = json.loads(rules_p.read_text(encoding="utf-8")) if rules_p.exists() else {}
    return site, rules


def is_child_person(p: dict) -> bool:
    if p.get("died") or p.get("adult"):
        return False
    y = extract_year(p.get("born", ""))
    if y:
        return datetime.date.today().year - y <= 13
    if p.get("under13"):
        return True
    return bool(p.get("living")) and p.get("gen", 1) <= 0


def is_living_privacy(p: dict, rules: dict | None = None) -> bool:
    if p.get("died"):
        return False
    if p.get("living"):
        return True
    born = p.get("born", "") or ""
    if "living" in born.lower():
        return True
    r = rules or {}
    cutoff = int(r.get("living_cutoff_year", 1917))
    max_gen = int(r.get("living_max_gen", 3))
    y = extract_year(born)
    if y is not None:
        return y >= cutoff
    return p.get("gen", 99) <= max_gen


def is_private_site_source(sid: str, title: str = "", rules: dict | None = None) -> bool:
    r = rules or {}
    clean_titles = r.get("clean_site_titles") or {}
    if sid in clean_titles:
        return False
    hidden = set(r.get("hidden_site_sources") or [])
    prefixes = tuple(r.get("hidden_source_prefixes") or DEFAULT_HIDDEN_PREFIXES)
    subs = tuple(s.lower() for s in (r.get("hidden_source_title_substrings") or DEFAULT_HIDDEN_TITLE_SUBS))
    if sid in hidden or sid.startswith(prefixes):
        return True
    tl = (title or "").lower()
    return any(sub in tl for sub in subs)


def build_extra_region_states(rules: dict | None = None) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for ctry, states in ((rules or {}).get("extra_region_states") or {}).items():
        out[fold(ctry)] = {fold(st) for st in states}
    return out


def build_city_leak_re(rules: dict | None = None):
    raw_pat = (rules or {}).get("city_leak_regex")
    if raw_pat:
        return re.compile(raw_pat, re.I)
    terms = (rules or {}).get("city_leak_terms") or []
    if not terms:
        return None
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in terms) + r")\b", re.I)


def validate_living_career_place(place: str, rules: dict | None = None) -> bool:
    parts = [x.strip() for x in (place or "").split(",") if x.strip()]
    if len(parts) == 1:
        return fold(parts[0]) in BARE_COUNTRIES_FOLD
    if len(parts) == 2:
        reg, ctry = fold(parts[0]), fold(parts[1])
        if ctry in US_COUNTRIES_FOLD and reg in US_ST_FOLD:
            return True
        if ctry == "canada" and reg in CA_PROVS_FOLD:
            return True
        if ctry in ("united kingdom", "uk") and reg in UK_REGIONS_FOLD:
            return True
        extra = build_extra_region_states(rules)
        if ctry in extra and reg in extra[ctry]:
            return True
    return False


def living_place(place: str | None, rules: dict | None = None) -> str:
    """Reduce a living person's place to state/region and country. When unsure, keep only the country."""
    parts = [x.strip() for x in (place or "").split(",") if x.strip()]
    if not parts:
        return ""
    if fold(parts[-1]) in US_COUNTRIES_FOLD:
        if len(parts) == 1:
            return "United States"
        parts = parts[:-1]
        return US_ST[parts[-1]] + ", United States" if parts[-1] in US_ST else "United States"
    if parts[-1] in US_ST:
        return US_ST[parts[-1]] + ", United States"
    country = parts[-1]
    if len(parts) == 1:
        return country if fold(country) in BARE_COUNTRIES_FOLD else ""
    ctry, region = fold(country), parts[-2]
    r = rules or {}
    cities = {fold(c) for k, v in (r.get("strip_cities_by_country") or {}).items() if fold(k) == ctry for c in v}
    if fold(region) in cities:
        return f"{parts[-3]}, {country}" if len(parts) >= 3 else country
    known = {"canada": CA_PROVS_FOLD, "united kingdom": UK_REGIONS_FOLD, "uk": UK_REGIONS_FOLD}.get(ctry, set())
    known = known | build_extra_region_states(r).get(ctry, set())
    # "Town, Country" must not show the town. "Town, Region, Country" already names the region second.
    if fold(region) in known or (len(parts) >= 3 and not known):
        return f"{region}, {country}"
    return country


def check_living_pii_text(text: str, label: str, rules: dict | None = None) -> list[str]:
    errs: list[str] = []
    if not text:
        return errs
    if "private_archive" in text.lower():
        errs.append(f"{label} references private_archive")
    if EMAIL_RE.search(text):
        errs.append(f"{label} contains email address")
    if PHONE_RE.search(text):
        errs.append(f"{label} contains phone number")
    if ZIP_RE.search(text):
        errs.append(f"{label} contains ZIP code")
    if STREET_RE.search(text):
        errs.append(f"{label} contains street address")
    if MONTH_DAY_RE.search(text) or NUMERIC_DOB_RE.search(text):
        errs.append(f"{label} contains exact month/day date")
    if HEALTH_RE.search(text):
        errs.append(f"{label} contains health/medical details")
    if TOWN_US_RE.search(text):
        errs.append(f"{label} contains US city/town + state")
    extra = build_extra_region_states(rules)
    for ctry_orig, states in ((rules or {}).get("extra_region_states") or {}).items():
        st_fold = extra.get(fold(ctry_orig), set())
        rx = re.compile(rf"\b([A-ZÁÉÍÓÚÑ][A-Za-záéíóúñ]+(?:\s+[A-Za-záéíóúñ]+){{0,3}}),\s*{re.escape(ctry_orig)}\b")
        for m in rx.finditer(text):
            if fold(m.group(1)) not in st_fold:
                errs.append(f"{label} contains {ctry_orig} city/town ({m.group(0)!r})")
    city_re = build_city_leak_re(rules)
    if city_re and city_re.search(text):
        errs.append(f"{label} contains city/town or local school name")
    return errs
