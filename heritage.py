"""Optional multi-heritage fields: native-script names, naming conventions, lineage tags,
place precision, event categories, original-calendar dates, oral testimony and
historical place names.

Every field is opt-in per person, event or source. A tree that uses none of them
builds exactly as before. Shared by explorer.py, check_integrity.py and
research_index.py so validation and privacy rules live in one place.
"""
from __future__ import annotations

import re
import unicodedata

PRECISIONS = ("city", "region", "border_shift")
CATEGORIES = ("migration", "partition_displacement", "refuge", "indenture", "sovereignty_shift")
HOUSE_TYPES = (
    "initials", "patronymic", "married_name", "inti_peru", "tharavad", "illom", "clan", "house",
)
SOURCE_TYPES = ("oral_testimony",)
LANG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z]{2,8})?$")
# Free text in these per-language fields can only be privacy-checked in English and Spanish,
# so other languages are published for deceased adults only.
LOCALIZED_KEY_RE = re.compile(r"^(?:notes|role|summary|program|title)_(?!es$)[a-z]{2,3}$")

# (old name, current name, year the name changed, lat, lon)
HISTORICAL_PLACES = (
    ("Bombay", "Mumbai", 1995, 19.076, 72.878),
    ("Madras", "Chennai", 1996, 13.083, 80.271),
    ("Calcutta", "Kolkata", 2001, 22.573, 88.364),
    ("Poona", "Pune", 1978, 18.520, 73.857),
    ("Baroda", "Vadodara", 1974, 22.307, 73.181),
    ("Cawnpore", "Kanpur", 1948, 26.450, 80.332),
    ("Bangalore", "Bengaluru", 2014, 12.972, 77.595),
    ("Trivandrum", "Thiruvananthapuram", 1991, 8.524, 76.937),
    ("Calicut", "Kozhikode", 1990, 11.259, 75.780),
    ("Cochin", "Kochi", 1996, 9.931, 76.267),
    ("Tanjore", "Thanjavur", 1949, 10.787, 79.138),
    ("Trichinopoly", "Tiruchirappalli", 1949, 10.791, 78.705),
    ("Lyallpur", "Faisalabad, Pakistan", 1977, 31.418, 73.079),
    ("Montgomery", "Sahiwal, Pakistan", 1966, 30.666, 73.102),
    ("Rangoon", "Yangon, Myanmar", 1989, 16.841, 96.173),
    ("Dacca", "Dhaka, Bangladesh", 1982, 23.810, 90.413),
)

_SOUTH_ASIA_CONTEXT = frozenset(
    "india|british india|pakistan|west pakistan|east pakistan|bangladesh|burma|myanmar|ceylon|sri lanka|"
    "punjab|bengal|west bengal|east bengal|bombay presidency|madras presidency|united provinces|sind|sindh|"
    "maharashtra|tamil nadu|kerala|karnataka|gujarat|uttar pradesh|travancore|malabar|mysore|hyderabad|delhi"
    .split("|")
)
# Names that are unambiguous even with no country after them
_BARE_OK = frozenset(("bombay", "madras", "calcutta", "lyallpur", "cawnpore", "trichinopoly", "tanjore", "dacca"))

KINSHIP_PACK_LANGS = frozenset(("hi", "pa", "ta", "kn", "ml", "te"))
_SOUTH_ASIA_HOUSE_TYPES = frozenset(("inti_peru", "tharavad", "illom"))
# Devanagari, Gurmukhi, Tamil, Telugu, Kannada, Malayalam Unicode blocks
_SOUTH_ASIA_SCRIPT_RE = re.compile(r"[\u0900-\u097F\u0A00-\u0A7F\u0B80-\u0D7F]")
_SOUTH_ASIA_PLACES = (_SOUTH_ASIA_CONTEXT - {"delhi"}) | frozenset(
    "nepal|bhutan|andhra pradesh|telangana|madhya pradesh|himachal pradesh|rajasthan|haryana|"
    "bihar|odisha|orissa|assam|goa|kashmir|jammu and kashmir|new delhi|mumbai|chennai|kolkata|"
    "bengaluru|bangalore|lahore|karachi|amritsar|jalandhar|ludhiana|chandigarh|kochi|thiruvananthapuram"
    .split("|")
)


def _text(value: object) -> str:
    return unicodedata.normalize("NFC", value).strip() if isinstance(value, str) else ""


def native_name(person: dict) -> dict | None:
    """Return {'t': text, 'l': lang} for a string or {"text", "lang"} native_name."""
    raw = person.get("native_name")
    if isinstance(raw, dict):
        text, lang = _text(raw.get("text")), _text(raw.get("lang"))
    else:
        text, lang = _text(raw), ""
    if not text:
        return None
    return {"t": text, "l": lang} if LANG_RE.match(lang) else {"t": text}


def house_names(person: dict) -> list[list[str]]:
    raw = person.get("house_or_patronymic")
    items = raw if isinstance(raw, list) else [raw]
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        kind, value = _text(item.get("type")), _text(item.get("value"))
        if kind in HOUSE_TYPES and value:
            out.append([kind, value])
    return out


def lineage_tags(person: dict) -> list[list[str]]:
    out = []
    for item in person.get("lineage_tags") or []:
        if isinstance(item, dict):
            label, value = _text(item.get("label")), _text(item.get("value"))
            if label and value:
                out.append([label, value])
    return out


def _birth_order(person: dict) -> int:
    """Position among siblings (1 = eldest), or 0 when not recorded."""
    value = person.get("birth_order")
    return value if type(value) is int and value > 0 else 0


def search_text(person: dict) -> str:
    """Words from the optional fields that search and research.py should match."""
    parts = []
    nn = native_name(person)
    if nn:
        parts.append(nn["t"])
    parts += [value for _, value in house_names(person)]
    parts += [f"{label} {value}" for label, value in lineage_tags(person)]
    return " ".join(parts)


def _year(value: object) -> int | None:
    found = re.findall(r"\b\d{4}\b", value) if isinstance(value, str) else []
    return int(found[0]) if found else None


def match_historical(place: str, extra: list | None = None) -> tuple | None:
    """Find a historical name in a South Asian place string ('Bombay, New York' does not match)."""
    if not isinstance(place, str) or not place.strip() or "(now " in place.lower():
        return None
    parts = [p.strip().lower() for p in place.split(",") if p.strip()]
    for row in list(extra or []) + list(HISTORICAL_PLACES):
        old = str(row[0]).lower()
        if old not in parts:
            continue
        rest = parts[parts.index(old) + 1:]
        if (not rest and old in _BARE_OK) or any(p in _SOUTH_ASIA_CONTEXT for p in rest):
            return tuple(row)
    return None


def current_name(place: str, date: object = None, extra: list | None = None) -> str:
    """'Mumbai' for a Bombay record dated before the rename, else ''."""
    row = match_historical(place, extra)
    if not row:
        return ""
    year = _year(date)
    if year is not None and row[2] and year > int(row[2]):
        return ""
    return str(row[1])


def person_fields(person: dict, *, living: bool, child: bool) -> dict:
    """Extra explorer node fields for one person, after privacy rules.

    Children under 13: native name only (it is a name).
    Living people: native name and naming convention. No lineage tags (village, gotra and
    similar reveal more than state/country), no original-calendar dates and no free text in
    languages the privacy checks cannot read.
    """
    out: dict = {}
    nn = native_name(person)
    if nn:
        out["nn"] = nn
    if child:
        return out
    if _birth_order(person):
        out["bo"] = _birth_order(person)
    hp = house_names(person)
    if hp:
        out["hp"] = hp
    if living:
        return out
    lt = lineage_tags(person)
    if lt:
        out["lt"] = lt
    for field, key in (("birthplace_precision", "bpx"), ("deathplace_precision", "dpx")):
        if person.get(field) in PRECISIONS[1:]:
            out[key] = person[field]
    for field, key in (("born_orig_date", "bod"), ("died_orig_date", "dod")):
        if _text(person.get(field)):
            out[key] = _text(person[field])
    localized = {k: v for k, v in person.items() if re.match(r"^notes_(?!es$)[a-z]{2,3}$", k) and v}
    if localized:
        out["l10n"] = localized
    return out


def event_meta(event: dict, *, living: bool, extra: list | None = None) -> dict:
    """Precision, category, original date and current place name for a migration or life event."""
    meta: dict = {}
    if event.get("precision") in PRECISIONS[1:]:
        meta["pr"] = event["precision"]
    if event.get("category") in CATEGORIES:
        meta["cat"] = event["category"]
    if living:
        return meta
    if _text(event.get("orig_date")):
        meta["od"] = _text(event["orig_date"])
    date = event.get("date")
    to_now = current_name(event.get("to") or event.get("place") or "", date, extra)
    from_now = current_name(event.get("from") or "", date, extra)
    if to_now:
        meta["now"] = to_now
    if from_now:
        meta["fnow"] = from_now
    return meta


def validate_person(person: dict) -> list[str]:
    """Shape errors in the optional fields. Privacy text checks are the caller's job."""
    errs: list[str] = []
    pid = person.get("id", "?")
    if "native_name" in person:
        raw = person["native_name"]
        if not native_name(person):
            errs.append(f"{pid}: native_name must be a non-empty string or {{'text', 'lang'}}")
        elif isinstance(raw, dict) and raw.get("lang") and not LANG_RE.match(str(raw["lang"])):
            errs.append(f"{pid}: native_name.lang must be a language code such as 'hi' or 'ta'")
    if "birth_order" in person and not _birth_order(person):
        errs.append(f"{pid}: birth_order must be a whole number, 1 for the eldest")
    if "single_name" in person and not isinstance(person["single_name"], bool):
        errs.append(f"{pid}: single_name must be true or false")
    if "house_or_patronymic" in person:
        raw = person["house_or_patronymic"]
        count = len(raw) if isinstance(raw, list) else 1
        if len(house_names(person)) != count:
            errs.append(f"{pid}: house_or_patronymic needs 'type' (one of {', '.join(HOUSE_TYPES)}) and 'value'")
    if "lineage_tags" in person:
        raw = person["lineage_tags"]
        if not isinstance(raw, list) or len(lineage_tags(person)) != len(raw):
            errs.append(f"{pid}: lineage_tags must be a list of {{'label', 'value'}} strings")
    for field in ("birthplace_precision", "deathplace_precision"):
        if field in person and person[field] not in PRECISIONS:
            errs.append(f"{pid}: {field} must be one of {', '.join(PRECISIONS)}")
    for kind in ("migrations", "ev"):
        for i, event in enumerate(person.get(kind) or []):
            if not isinstance(event, dict):
                continue
            if "precision" in event and event["precision"] not in PRECISIONS:
                errs.append(f"{pid}: {kind}[{i}].precision must be one of {', '.join(PRECISIONS)}")
            if "category" in event and event["category"] not in CATEGORIES:
                errs.append(f"{pid}: {kind}[{i}].category must be one of {', '.join(CATEGORIES)}")
    return errs


def validate_source(sid: str, source: dict) -> list[str]:
    if source.get("type") != "oral_testimony":
        return []
    errs = []
    if not _text(source.get("informant")):
        errs.append(f"source {sid}: oral_testimony needs an informant")
    if not _year(source.get("recorded")):
        errs.append(f"source {sid}: oral_testimony needs a recorded date with a year")
    return errs


def _is_south_asia_place(place: object) -> bool:
    if not isinstance(place, str) or not place.strip():
        return False
    if match_historical(place):
        return True
    parts = [p.strip().lower() for p in place.split(",") if p.strip()]
    if any(p in _SOUTH_ASIA_PLACES for p in parts):
        return True
    return bool(parts) and parts[-1] == "delhi"


def has_south_asia_kinship_signal(site: dict, people: list[dict], langs: list[str] | None = None) -> bool:
    """True when site config or tree data contains South Asian heritage signals."""
    lang_list = langs if langs is not None else (site.get("languages") or [])
    for code in lang_list:
        if isinstance(code, str) and code.split("-", 1)[0].strip().lower() in KINSHIP_PACK_LANGS:
            return True
    for person in people or ():
        if not isinstance(person, dict):
            continue
        nn = native_name(person)
        if nn:
            lang = nn.get("l", "").split("-", 1)[0].lower()
            if lang in KINSHIP_PACK_LANGS or _SOUTH_ASIA_SCRIPT_RE.search(nn["t"]):
                return True
        if any(kind in _SOUTH_ASIA_HOUSE_TYPES for kind, _ in house_names(person)):
            return True
        for k, v in person.items():
            if v and isinstance(k, str) and LOCALIZED_KEY_RE.match(k):
                if k.rsplit("_", 1)[-1] in KINSHIP_PACK_LANGS:
                    return True
        for field in ("birthplace", "deathplace", "burial_place", "residence"):
            if _is_south_asia_place(person.get(field)):
                return True
        for kind in ("migrations", "ev"):
            for ev in person.get(kind) or ():
                if isinstance(ev, dict) and any(_is_south_asia_place(ev.get(f)) for f in ("from", "to", "place")):
                    return True
    return False


def resolve_kinship_packs(site: dict, people: list[dict], langs: list[str] | None = None) -> list[str] | None:
    """Resolve `C.kinPacks` for the explorer UI.

    An explicit `kinship_packs` value in site.json always wins (`[]` or `false` hides,
    a list restricts/force-enables). When omitted, enable all packs (`None`) only if
    South Asian heritage signals are detected in the site or people data; otherwise `[]`.
    """
    if isinstance(site, dict) and "kinship_packs" in site and site["kinship_packs"] is not None:
        raw = site["kinship_packs"]
        if raw is False:
            return []
        if isinstance(raw, list):
            return raw
    return None if has_south_asia_kinship_signal(site or {}, people, langs) else []


def parent_cycles(people: list[dict]) -> list[str]:
    """People who are their own ancestor. Cousin marriage is not a cycle and is never reported.

    Iterative, so a corrupt file cannot overflow the stack.
    """
    parents = {p["id"]: [r.get("id") for r in p.get("parents", [])] for p in people if "id" in p}
    state: dict[str, int] = {}
    found: list[str] = []
    for start in parents:
        if start in state:
            continue
        state[start] = 1
        stack = [(start, iter(parents[start]))]
        while stack:
            node, rest = stack[-1]
            nxt = next(rest, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
            elif state.get(nxt) == 1:
                found.append(nxt)
            elif nxt in parents and nxt not in state:
                state[nxt] = 1
                stack.append((nxt, iter(parents[nxt])))
    return sorted(set(found))
