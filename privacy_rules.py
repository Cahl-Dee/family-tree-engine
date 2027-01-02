"""Shared configuration and privacy validation helpers for family-tree-engine.

Loaded by build.py, explorer.py, check_integrity.py, research.py, and tests/smoke.py
so privacy rules and site metadata stay in one place with zero drift.
"""
from __future__ import annotations

import datetime
from functools import lru_cache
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
    "DC": "District of Columbia", "D.C.": "District of Columbia", "District of Columbia": "District of Columbia",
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
def _load_gazetteer_places() -> tuple[frozenset[str], dict[str, frozenset[str]]]:
    """Load world country names/aliases and admin1 regions from gazetteer.json once."""
    gz_path = pathlib.Path(__file__).resolve().parent / "gazetteer.json"
    if not gz_path.exists():
        return frozenset(), {}
    try:
        raw = json.loads(gz_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset(), {}
    def _f(s: str) -> str:
        s2 = s.casefold().translate(str.maketrans({
            "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ð": "d", "Ð": "d",
            "ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "þ": "th", "Þ": "th", "ı": "i",
            "أ": "ا", "إ": "ا", "آ": "ا", "ی": "ي", "ک": "ك",
            "\u02bb": "", "\u02bc": "",
        }))
        stripped = "".join(
            c for c in unicodedata.normalize("NFKD", s2)
            if not (
                (0x0300 <= ord(c) <= 0x036F)
                or (0x0591 <= ord(c) <= 0x05C7)
                or (0x064B <= ord(c) <= 0x065F)
                or ord(c) == 0x0670
            )
        )
        return unicodedata.normalize("NFC", stripped)
    countries: set[str] = set()
    for name in raw.get("countries", ()):
        countries.add(_f(name))
    for alias in raw.get("country_aliases", ()):
        countries.add(_f(alias))
    admin1: dict[str, frozenset[str]] = {}
    for c_name, regs in (raw.get("admin1") or {}).items():
        ck = _f(c_name)
        countries.add(ck)
        if isinstance(regs, dict):
            admin1[ck] = frozenset(_f(r) for r in regs)
    for alias, target in (raw.get("country_aliases") or {}).items():
        tk = _f(target)
        if tk in admin1:
            admin1.setdefault(_f(alias), admin1[tk])
    for alias, target in (
        ("deutschland", "germany"), ("osterreich", "austria"), ("schweiz", "switzerland"),
        ("italia", "italy"), ("espana", "spain"), ("brasil", "brazil"), ("polska", "poland"),
        ("rossiya", "russia"), ("россия", "russia"),
    ):
        if target in admin1:
            admin1.setdefault(alias, admin1[target])
    return frozenset(countries), admin1


_GZ_COUNTRIES_FOLD, _GZ_ADMIN1_FOLD = _load_gazetteer_places()

BARE_COUNTRIES_FOLD = US_COUNTRIES_FOLD | UK_REGIONS_FOLD | _GZ_COUNTRIES_FOLD | {
    "uk", "taiwan", "hong kong", "macau", "macao", "singapore", "malaysia",
    "philippines", "pakistan", "bangladesh", "sri lanka", "nepal",
    "deutschland", "osterreich", "schweiz", "italia", "espana", "brasil", "polska",
    "ukraine", "украина", "украіна", "belarus", "беларусь", "білорусь",
    "lithuania", "russia", "россия", "hungary", "czech republic", "czechia",
    "slovakia", "romania", "latvia", "estonia", "moldova",
    "nigeria", "ghana", "kenya", "south africa", "ethiopia", "jamaica", "barbados",
    "trinidad and tobago", "haiti", "guyana", "puerto rico",
    "中国", "中國", "台湾", "台灣", "臺灣", "香港", "澳门", "澳門", "日本",
    "भारत", "ভারত", "இந்தியா", "বাংলাদেশ", "پاکستان",
    "ประเทศไทย", "ישראל", "ארץ ישראל", "հայաստան", "საქართველო",
    "қазақстан", "ўзбекистон", "azərbaycan", "ኢትዮጵያ", "suid-afrika", "aotearoa",
}

DEFAULT_HIDDEN_PREFIXES = ("own_", "email_", "drive_")
DEFAULT_HIDDEN_TITLE_SUBS = ("(private", "private)", "family email", "google drive:")

_MON_NAMES = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_MON_EURO_NAMES = (
    r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre|"
    r"janvier|f[eé]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[eé]cembre|"
    r"januar|februar|m[aä]rz|april|juni|juli|oktober|dezember|"
    r"gennaio|febbraio|aprile|maggio|giugno|luglio|settembre|ottobre|dicembre|"
    r"stycznia|lutego|marca|kwietnia|maja|czerwca|lipca|sierpnia|wrze[sś]nia|pa[zź]dziernika|listopada|grudnia|"
    r"januari|februari|maart|mei|augustus|januarie|februarie|junie|julie|desember|"
    r"janu[aá]r|febru[aá]r|m[aá]rcius|[aá]prilis|m[aá]jus|j[uú]nius|j[uú]lius|augusztus|szeptember|okt[oó]ber|"
    r"ledna|[uú]nora|b[rř]ezna|dubna|kv[eě]tna|[cč]ervna|[cč]ervence|srpna|z[aá][rř][ií]|[rř][ií]jna|listopadu|prosince|"
    r"janeiro|fevereiro|mar[cç]o|maio|junho|julho|setembro|outubro|novembro|dezembro|"
    r"maret|mac|jun|julai|agustus|ogos|nopember|disember)"
)
_MON_CYR_NAMES = r"(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря|січня|лютого|березня|квітня|травня|червня|липня|серпня|вересня|жовтня|листопада|грудня)"
_MON_HE_NAMES = r"(?:ינואר|פברואר|מרץ|מרס|אפריל|מאי|יוני|יולי|אוגוסט|ספטמבר|אוקטובר|נובמבר|דצמבר|תשרי|חשון|חשוון|כסלו|טבת|שבט|אדר|ניסן|אייר|סיון|סיוון|תמוז|אב|אלול)"
_MON_TH_NAMES = r"(?:มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม|ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.)"
MONTH_DAY_RE = re.compile(
    rf"\b(?:\d{{1,2}}\.?\s+(?:de\s+)?(?:{_MON_NAMES}|{_MON_EURO_NAMES}|{_MON_CYR_NAMES})\b|{_MON_NAMES}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b)"
    rf"|\b(?:19|20)\d{{2}}\.\s*{_MON_EURO_NAMES}\s+\d{{1,2}}\."
    rf"|\d{{1,2}}\s+ב?-?{_MON_HE_NAMES}\s+\d{{4}}|(?:[א-ת]{{1,2}}[״\"']?[א-ת]?)\s+ב{_MON_HE_NAMES}\s+[א-ת]{{2,5}}[״\"'][א-ת]"
    rf"|\d{{1,2}}\s+{_MON_TH_NAMES}\s+\d{{4}}"
    r"|\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日"
    r"|(?:明治|大正|昭和|平成|令和)\s*(?:元|\d{1,2})\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日",
    re.I,
)
NUMERIC_DOB_RE = re.compile(
    r"\b(?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])[/-](?:19|20)\d{2}\b"
    r"|\b(?:0?[1-9]|[12]\d|3[01])[/-](?:0?[1-9]|1[0-2])[/-](?:19|20)\d{2}\b"
    r"|\b(?:0?[1-9]|[12]\d|3[01])\.(?:0?[1-9]|1[0-2])\.(?:19|20)\d{2}\b"
    r"|\b(?:19|20)\d{2}-(?:0?[1-9]|1[0-2])-(?:0?[1-9]|[12]\d|3[01])\b"
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+")
ZIP_RE = re.compile(
    r"(?<![$,.\d])\b\d{5}(?:-\d{4})?\b(?![,\d])"
    r"|\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b"
    r"|\b[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]\s*\d[ABCEGHJ-NPRSTV-Z]\d\b"
)
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)\s*|\b\d{3,4}[\s.-])\d{3,4}[\s.-]\d{4}\b"
    r"|\b\d{3}-\d{4}\b|\b0[346]-\d{4}-\d{4}\b|\b0(?:[23489]|5\d)-?\d{7}\b|\+972[\s.-]?\d{1,2}[\s.-]?\d{7}\b"
)
STREET_RE = re.compile(
    r"\b\d{1,6}\s+(?:[NSEW]\.?\s+)?[A-Z0-9][A-Za-z0-9.'-]*(?:\s+[A-Z0-9][A-Za-z0-9.'-]*){0,3}\s+"
    r"(?:St(?:reet)?|Ave(?:nue)?|Rd|Road|Blvd|Boulevard|Dr(?:ive)?|Ln|Lane|Ct|Court|Pl(?:ace)?|Way|Pkwy|Parkway|Cir(?:cle)?|Ter(?:race)?|Hwy|Highway)\b\.?"
    r"|\bP\.?\s*O\.?\s*Box\s+\d+\b"
    r"|\b(?:Calle|Avenida|Av\.|Carrera|Cra\.|Jir[oó]n|Jr\.|Pasaje|Diagonal|Transversal|Rua|Rue|Via|Viale|Corso|Piazza|Jalan|Jl\.|Lorong)\s+(?:\d+|[A-ZÀ-ÖØ-Þ][\w.'-]+(?:\s+[\w.'-]+){0,4}),?\s*(?:#|No\.?|N°|n\.º)?\s*\d+(?:-\d+)?\b"
    r"|\b\d{1,6}(?:\s*(?:bis|ter))?\s+(?:rue|avenue|ave\.?|boulevard|boul\.?|blvd\.?|allée|allee|chemin|impasse|place)\s+(?:de\s+la\s+|de\s+l['’]|des?\s+|du\s+|d['’])?[^\W\d_][\w.'-]+"
    r"|\b[A-ZÄÖÜ][A-Za-zäöüß-]+\s?(?:straße|strasse|str\.|gasse)\s+\d+[a-z]?\b"
    r"|\b(?:\d{1,5}\s+)?[A-ZÀ-ÖØ-Þ][\w'-]+(?:straat|laan|weg|gracht|plein)(?:\s+\d+[a-z]?)?\b(?=\s*,|\s+\d|\s|$)"
    r"|\b[\w'-]+\s+(?:utca|út|tér|körút)\s+\d+[a-z]?\b"
    r"|\b(?:ul|ulica|al|aleja)\.?\s+[\w.'-]+(?:\s+[\w.'-]+){0,3}\s+\d+[a-z]?\b"
    r"|\b(?:ул|улица|вул|вулиця|пр-т|проспект|пер|переулок|пров)\.?\s+[\w.'-]+(?:\s+[\w.'-]+){0,3},?\s*(?:д\.?\s*)?\d+"
    r"|[\u4e00-\u9fff]+(?:路|街|道|巷|弄|胡同)\s*\d+\s*[号號]"
    r"|\d+\s*丁目\s*\d+\s*番(?:\s*\d+\s*号)?"
    r"|(?:ถนน|ซอย)\s*[\u0e00-\u0e7f]+(?:\s*\d+)?"
    r"|(?:רחוב|רח['׳״]|שדרות|שד['׳״]|דרך|סמטת)\s+[\u0590-\u05ff\"'-]+(?:\s+[\u0590-\u05ff\"'-]+){0,2}\s+\d+",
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
_US_ST_CASE = tuple(US_ST.keys()) + ("D.C.", "Hawai\u02bbi", "Hawai'i")
_ST_PAT = "|".join(re.escape(k) for k in sorted(_US_ST_CASE, key=len, reverse=True))
_TW_PAT = r"(?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)|St\.)(?: (?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)))*"
_CRED_PAT = r"(?:CCC-SLP|SLP|RN|LCSW|LMHC|LMSW|Ph\.?D|M\.?D|D\.?O|M\.?S|M\.?A|M\.?S\.?W|B\.?S|B\.?A|B\.?S\.?E\.?E|M\.?B\.?A|M\.?Ed|Ed\.?D|Psy\.?D|J\.?D|CPA|Esq|Jr|Sr|II|III|IV|DDS|DVM|DPT|OTR|PT|NP|PE|PA-C|FACS|FACP)"
TOWN_US_RE = re.compile(rf"\b{_TW_PAT}(?: and {_TW_PAT})*,\s*(?:{_ST_PAT})(?!\w)(?!\s*,\s*(?:{_CRED_PAT}|{_ST_PAT})(?!\w))")

_YEAR_RE = re.compile(r"\d{3,4}")
_HAS_DIGIT_RE = re.compile(r"\d")
_TODAY_YEAR = datetime.date.today().year
_KNOWN_REGION_MAPS = {
    "canada": CA_PROVS_FOLD,
    "united kingdom": UK_REGIONS_FOLD,
    "uk": UK_REGIONS_FOLD,
}


_FOLD_EXTRA = str.maketrans({
    "ł": "l", "Ł": "l",
    "đ": "d", "Đ": "d",
    "ð": "d", "Ð": "d",
    "ø": "o", "Ø": "o",
    "æ": "ae", "Æ": "ae",
    "þ": "th", "Þ": "th",
    "ı": "i",
    "أ": "ا", "إ": "ا", "آ": "ا", "ی": "ي", "ک": "ك",
    "\u02bb": "", "\u02bc": "",
})

_WAREKI_BASE = {"明治": 1867, "大正": 1911, "昭和": 1925, "平成": 1988, "令和": 2018}
_WAREKI_RE = re.compile(r"(明治|大正|昭和|平成|令和)\s*(元|\d{1,2})\s*年")
_THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
_THAI_BE_RE = re.compile(
    rf"(?:พ\.ศ\.|B\.?E\.?)\s*(2[456]\d{{2}})|(?:{_MON_TH_NAMES})\s*(2[456]\d{{2}})",
    re.I,
)
# Non-Gregorian / open-ended dates that extract_year() cannot safely convert to a bounded Gregorian birth year.
# Fail closed to living when no death date is recorded.
_AMBIGUOUS_CALENDAR_RE = re.compile(
    r"@#D(?:HIJRI|FRENCH\s+R|JULIAN|UNKNOWN|JALALI|PERSIAN)@"
    r"|\b(?:A\.?H\.?|H\.|S\.?H\.?|A\.?P\.?)\s*\d{2,4}\b"
    r"|\b\d{3,4}\s*(?:A\.?H\.?|S\.?H\.?|A\.?P\.?)\b"
    r"|\b(?:Muharram|Safar|Rabi(?:['’\s-]*(?:al-)?(?:Awwal|Thani|I|II))?|Jumada|Rajab|Sha['’]?ban|Ramadan|Shawwal|Dhu[\s-]+al-(?:Qa['’]?dah|Hijjah))\b"
    r"|\b(?:Farvardin|Ordibehesht|Khordad|Mordad|Shahrivar|Aban|Azar|Bahman|Esfand)\b"
    r"|\b(?:Vend[eé]miaire|Brumaire|Frimaire|Niv[oô]se|Pluvi[oô]se|Vent[oô]se|Germinal|Flor[eé]al|Prairial|Messidor|Thermidor|Fructidor)\b",
    re.I,
)
_OPEN_AFTER_BIRTH_RE = re.compile(r"^\s*(?:aft\.?|after|from)\b", re.I)
_NON_ASCII_NON_THAI_DIGIT_RE = re.compile(r"[\u0660-\u0669\u06f0-\u06f9\u0966-\u096f\u09e6-\u09ef\u0a66-\u0a6f\u0ae6-\u0aef\u0b66-\u0b6f\u0be6-\u0bef\u0c66-\u0c6f\u0ce6-\u0cef\u0d66-\u0d6f]")
_RELATIONAL_PREFIX_WORDS = (
    r"(?:mother|father|parent|wife|husband|spouse|widow|widower|consort|"
    r"son|daughter|child|baby|infant|brother|sister|sibling|"
    r"grandmother|grandfather|grandparent|grandson|granddaughter|"
    r"aunt|uncle|cousin|nephew|niece|in-law|relative|m\.|f\.|w\.|h\.|"
    r"madre|padre|esposa|esposo|viuda|viudo|hijo|hija|hermano|hermana|"
    r"n[eé]e|born|of|de|del|da|di|von|van)"
)
_NAME_PAREN_RE = re.compile(r"\s*\([^)]*\)")
_NAME_BRACKET_RE = re.compile(r"\s*\[[^\]]*\]")


def is_fail_closed_date_ambiguous(date_str: str | None) -> bool:
    """Return True when a birth date uses an unconvertible calendar, non-ASCII non-Thai digits, or open-ended AFT/after."""
    if not date_str:
        return False
    s = str(date_str).strip()
    if not s:
        return False
    if _AMBIGUOUS_CALENDAR_RE.search(s):
        return True
    if _OPEN_AFTER_BIRTH_RE.search(s):
        return True
    if _NON_ASCII_NON_THAI_DIGIT_RE.search(s):
        return True
    if "@#DHEBREW@" in s.upper():
        # Convertible only when a 5000-5999 Hebrew year is present
        if not re.search(r"\b5\d{3}\b", s):
            return True
    return False


def _clean_name_for_match(name: str) -> str:
    s = _NAME_PAREN_RE.sub(" ", str(name or "").replace("/", " "))
    s = _NAME_BRACKET_RE.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


_CJK_NAME_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")


def _name_match_candidates(living_names, own_name: str = "") -> list[str]:
    own_f = fold(_clean_name_for_match(own_name))
    out: list[str] = []
    seen: set[str] = set()
    for raw in living_names or ():
        cleaned = _clean_name_for_match(str(raw or ""))
        fc = fold(cleaned)
        if not fc or fc == own_f or fc in seen:
            continue
        words = [w for w in re.split(r"[\s,;/()\[\]-]+", fc) if w]
        is_cjk = bool(_CJK_NAME_RE.search(cleaned))
        # Allow spaceless CJK names (>=2 chars), multi-word names (>=5 folded chars),
        # or distinctive single-word names (>=6 folded chars, e.g. South Asian mononyms).
        if is_cjk:
            if len(cleaned) < 2:
                continue
        elif len(words) < 2:
            if len(fc) < 6:
                continue
        elif len(fc) < 5:
            continue
        seen.add(fc)
        out.append(cleaned)
    out.sort(key=len, reverse=True)
    return out


def _living_name_pattern(name: str) -> re.Pattern[str]:
    if _CJK_NAME_RE.search(name):
        # CJK text has no spaces between names and particles (e.g. '佐藤健一の母')
        return re.compile(re.escape(name.strip()), re.I | re.U)
    tokens = [t for t in re.split(r"[\s/]+", name.strip()) if t]
    # Allow optional GEDCOM slashes or whitespace/punctuation between tokens
    body = r"[\s/]+".join(re.escape(t) for t in tokens)
    return re.compile(rf"(?<!\w){body}(?!\w)", re.I | re.U)


def find_living_name_mentions(text: str | None, living_names, *, own_name: str = "") -> list[str]:
    """Return any living/private full names found embedded in a deceased relative's name/text field."""
    if not text:
        return []
    s = str(text)
    s_fold = fold(s)
    hits: list[str] = []
    for cand in _name_match_candidates(living_names, own_name=own_name):
        rx = _living_name_pattern(cand)
        if rx.search(s) or _living_name_pattern(fold(cand)).search(s_fold):
            hits.append(cand)
    return hits


def scrub_living_names_from_text(text: str | None, living_names, *, own_name: str = "") -> str:
    """Strip embedded living/private person names (and relational tails like ', mother of Alice Quill') from a name field.

    Handles lowercase, Title Case ('Baby Of Alice Quill'), ALL CAPS ('MOTHER OF ALICE QUILL'),
    and parenthetical/comma/dash relational phrases.
    """
    if not text:
        return ""
    s = str(text)
    cands = _name_match_candidates(living_names, own_name=own_name)
    if not cands:
        return s

    for cand in cands:
        rx_raw = _living_name_pattern(cand)
        rx_fold = _living_name_pattern(fold(cand))
        if not rx_raw.search(s) and not rx_fold.search(fold(s)):
            continue
        tok_pat = r"[\s/]+".join(re.escape(t) for t in re.split(r"[\s/]+", cand.strip()) if t)
        # 1. Remove parenthetical or bracketed clause containing the living name
        s = re.sub(rf"\s*[\(\[][^\)\]]*(?<!\w){tok_pat}(?!\w)[^\)\]]*[\)\]]", "", s, flags=re.I | re.U)
        # 2. Remove comma/semicolon/colon/dash trailing relational clause containing the living name
        s = re.sub(rf"\s*[,;:\-–—]\s*[^,;:\-–—]*(?<!\w){tok_pat}(?!\w)[^,;:\-–—]*", "", s, flags=re.I | re.U)
        # 3. Remove inline relational prefix + living name (case-insensitive: lowercase, Title Case, ALL CAPS)
        s = re.sub(
            rf"\b(?:{_RELATIONAL_PREFIX_WORDS}\s+){{1,3}}(?:of\s+|de\s+)?(?<!\w){tok_pat}(?!\w)",
            "",
            s,
            flags=re.I | re.U,
        )
        # 4. Fallback: remove any remaining bare occurrence of the living name (including diacritic-folded matches)
        s = rx_raw.sub("", s)
        if rx_fold.search(fold(s)):
            # Diacritic-insensitive fallback: drop matching token span on normalized tokens
            words = re.split(r"(\s+)", s)
            cand_toks = [fold(t) for t in re.split(r"[\s/]+", cand.strip()) if t]
            n_ct = len(cand_toks)
            word_idxs = [i for i, w in enumerate(words) if w and not w.isspace()]
            drop: set[int] = set()
            for wi in range(len(word_idxs) - n_ct + 1):
                chunk = [fold(words[word_idxs[wi + j]].strip("/,.;:()[]")) for j in range(n_ct)]
                if chunk == cand_toks:
                    for j in range(n_ct):
                        drop.add(word_idxs[wi + j])
            if drop:
                s = "".join(w for i, w in enumerate(words) if i not in drop)

    s = re.sub(r"\s*[,;:\-–—]+\s*$", "", s)
    s = re.sub(r"^\s*[,;:\-–—]+\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s
_PLACE_SEP_RE = re.compile(r"[,،、，]")
_CAUCASUS_GE_FOLD = frozenset({
    "tbilisi", "batumi", "kutaisi", "rustavi", "gori", "sukhumi", "zugdidi", "telavi", "poti",
    "adjara", "imereti", "kakheti", "abkhazia", "samegrelo", "guria", "kartli", "caucasus", "tiflis",
})
_US_ST_BY_FOLD = {k.lower(): v for k, v in US_ST.items()}


def _is_strip_mark(c: str) -> bool:
    o = ord(c)
    return (0x0300 <= o <= 0x036F) or (0x0591 <= o <= 0x05C7) or (0x064B <= o <= 0x065F) or o == 0x0670


@lru_cache(maxsize=4096)
def _fold_non_ascii(s: str) -> str:
    # casefold() turns ß/ẞ -> ss; _FOLD_EXTRA handles non-decomposing Latin/Arabic/Persian letters and ʻokina.
    # Only strip Latin diacritics, Hebrew niqqud & Arabic harakat (preserving Indic viramas and Japanese dakuten).
    s = s.casefold().translate(_FOLD_EXTRA)
    stripped = "".join(c for c in unicodedata.normalize("NFKD", s) if not _is_strip_mark(c))
    return unicodedata.normalize("NFC", stripped)


def fold(text: str | None) -> str:
    if not text:
        return ""
    s = text if isinstance(text, str) else str(text)
    if s.isascii():
        return s.lower()
    return _fold_non_ascii(s)


def extract_year(s: str | None) -> int | None:
    if not s:
        return None
    if len(s) == 4 and s.isascii() and s.isdigit():
        y = int(s)
        return y - 3760 if 5000 <= y <= 5999 else y
    s_norm = s.translate(_THAI_DIGITS) if any("\u0e50" <= c <= "\u0e59" for c in s) else s
    mw = _WAREKI_RE.search(s_norm)
    if mw:
        yr_num = 1 if mw.group(2) == "元" else int(mw.group(2))
        return _WAREKI_BASE[mw.group(1)] + yr_num
    mt = _THAI_BE_RE.search(s_norm)
    if mt:
        return int(mt.group(1) or mt.group(2)) - 543
    m = _YEAR_RE.findall(s_norm)
    if not m:
        return None
    y = int(m[-1])
    return y - 3760 if 5000 <= y <= 5999 else y


class _CompiledRules:
    __slots__ = (
        "living_cutoff_year",
        "living_max_gen",
        "clean_site_titles",
        "hidden_site_sources",
        "hidden_source_prefixes",
        "hidden_source_title_substrings",
        "extra_region_states",
        "extra_region_regexes",
        "strip_cities_by_country",
        "city_leak_re",
    )

    def __init__(self, rules: dict | None) -> None:
        r = rules or {}
        self.living_cutoff_year = int(r.get("living_cutoff_year", 1917))
        self.living_max_gen = int(r.get("living_max_gen", 3))
        self.clean_site_titles = r.get("clean_site_titles") or {}
        self.hidden_site_sources = frozenset(r.get("hidden_site_sources") or ())
        self.hidden_source_prefixes = tuple(r.get("hidden_source_prefixes") or DEFAULT_HIDDEN_PREFIXES)
        self.hidden_source_title_substrings = tuple(
            s.lower() for s in (r.get("hidden_source_title_substrings") or DEFAULT_HIDDEN_TITLE_SUBS)
        )

        extra_states: dict[str, frozenset[str]] = {}
        extra_regexes: list[tuple[str, frozenset[str], re.Pattern[str]]] = []
        for ctry_orig, states in (r.get("extra_region_states") or {}).items():
            st_fold = frozenset(fold(st) for st in states)
            extra_states[fold(ctry_orig)] = st_fold
            rx = re.compile(
                rf"\b([^\W\d_][\w'-]+(?:\s+[^\W\d_][\w'-]+){{0,3}}),\s*{re.escape(ctry_orig)}\b"
            )
            extra_regexes.append((ctry_orig, st_fold, rx))
        self.extra_region_states = extra_states
        self.extra_region_regexes = tuple(extra_regexes)

        strip_map: dict[str, set[str]] = {}
        for k, v in (r.get("strip_cities_by_country") or {}).items():
            fk = fold(k)
            bucket = strip_map.setdefault(fk, set())
            for c in v:
                bucket.add(fold(c))
        self.strip_cities_by_country = {k: frozenset(v) for k, v in strip_map.items()}

        raw_pat = r.get("city_leak_regex")
        if raw_pat:
            self.city_leak_re = re.compile(raw_pat, re.I)
        else:
            terms = r.get("city_leak_terms") or ()
            self.city_leak_re = (
                re.compile(r"\b(?:" + "|".join(re.escape(t) for t in terms) + r")\b", re.I) if terms else None
            )


_EMPTY_COMPILED_RULES = _CompiledRules(None)
_RULES_CACHE: dict[int, tuple[tuple, _CompiledRules]] = {}


def _rules_fingerprint(r: dict) -> tuple:
    extra = r.get("extra_region_states")
    strip = r.get("strip_cities_by_country")
    terms = r.get("city_leak_terms")
    hidden = r.get("hidden_site_sources")
    prefixes = r.get("hidden_source_prefixes")
    subs = r.get("hidden_source_title_substrings")
    clean = r.get("clean_site_titles")
    return (
        r.get("living_cutoff_year", 1917),
        r.get("living_max_gen", 3),
        r.get("city_leak_regex"),
        id(extra), len(extra) if extra else 0,
        id(strip), len(strip) if strip else 0,
        id(terms), len(terms) if terms else 0,
        id(hidden), len(hidden) if hidden else 0,
        id(prefixes), len(prefixes) if prefixes else 0,
        id(subs), len(subs) if subs else 0,
        id(clean), len(clean) if clean else 0,
    )


def _get_compiled_rules(rules: dict | None) -> _CompiledRules:
    if not rules:
        return _EMPTY_COMPILED_RULES
    key = id(rules)
    fp = _rules_fingerprint(rules)
    cached = _RULES_CACHE.get(key)
    if cached is not None and cached[0] == fp:
        return cached[1]
    if len(_RULES_CACHE) >= 64:
        _RULES_CACHE.clear()
    compiled = _CompiledRules(rules)
    _RULES_CACHE[key] = (fp, compiled)
    return compiled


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
        return _TODAY_YEAR - y <= 13
    if p.get("under13"):
        return True
    return bool(p.get("living")) and p.get("gen", 1) <= 0


def is_living_privacy(p: dict, rules: dict | None = None) -> bool:
    if p.get("private"):
        return True
    if p.get("died"):
        return False
    if p.get("living"):
        return True
    born = p.get("born", "") or ""
    if "living" in born.lower():
        return True
    if is_fail_closed_date_ambiguous(born):
        return True
    cr = _get_compiled_rules(rules)
    y = extract_year(born)
    if y is not None:
        return y >= cr.living_cutoff_year
    return p.get("gen", 99) <= cr.living_max_gen


def is_private_site_source(sid: str, title: str = "", rules: dict | None = None) -> bool:
    cr = _get_compiled_rules(rules)
    if sid in cr.clean_site_titles:
        return False
    if sid in cr.hidden_site_sources or sid.startswith(cr.hidden_source_prefixes):
        return True
    if not title:
        return False
    tl = title.lower()
    return any(sub in tl for sub in cr.hidden_source_title_substrings)


def build_extra_region_states(rules: dict | None = None) -> dict[str, set[str]]:
    cr = _get_compiled_rules(rules)
    return {k: set(v) for k, v in cr.extra_region_states.items()}


def build_city_leak_re(rules: dict | None = None):
    return _get_compiled_rules(rules).city_leak_re


_ADMIN1_SUFFIX_RE = re.compile(
    r"(?:\s+(?:oblast|krai|kray|guberniya|governorate|republic|ssr|область|край|губерния|губернія)|-(?:do|ken|fu|to))$",
    re.I,
)


def validate_living_career_place(place: str, rules: dict | None = None) -> bool:
    if not place:
        return False
    parts = [x.strip() for x in _PLACE_SEP_RE.split(place) if x.strip()]
    n = len(parts)
    if n == 1:
        return fold(parts[0]) in BARE_COUNTRIES_FOLD
    if n == 2:
        reg, ctry = fold(parts[0]), fold(parts[1])
        if ctry in US_COUNTRIES_FOLD and reg in US_ST_FOLD:
            return True
        if ctry == "canada" and reg in CA_PROVS_FOLD:
            return True
        if ctry in ("united kingdom", "uk") and reg in UK_REGIONS_FOLD:
            return True
        extra = _get_compiled_rules(rules).extra_region_states
        st_set = extra.get(ctry)
        if st_set is not None and reg in st_set:
            return True
        gz_regs = _GZ_ADMIN1_FOLD.get(ctry)
        if gz_regs is not None:
            if reg in gz_regs:
                return True
            reg_stripped = _ADMIN1_SUFFIX_RE.sub("", reg).strip()
            if reg_stripped and reg_stripped in gz_regs:
                return True
    return False


def living_place(place: str | None, rules: dict | None = None) -> str:
    """Reduce a living person's place to state/region and country. When unsure, keep only the country."""
    if not place:
        return ""
    parts = [x.strip() for x in _PLACE_SEP_RE.split(place) if x.strip()]
    if not parts:
        return ""
    last = parts[-1]
    last_f = fold(last)
    if last_f in US_COUNTRIES_FOLD:
        if len(parts) == 1:
            return "United States"
        prev = parts[-2]
        st = US_ST.get(prev) or _US_ST_BY_FOLD.get(fold(prev))
        return f"{st}, United States" if st else "United States"
    # Disambiguate "Tbilisi, Georgia" (Caucasus country) vs "Atlanta, Georgia" (US state)
    if last_f == "georgia" and len(parts) >= 2 and any(fold(p) in _CAUCASUS_GE_FOLD for p in parts[:-1]):
        return "Georgia"
    st = US_ST.get(last) or _US_ST_BY_FOLD.get(last_f)
    if st:
        return f"{st}, United States"
    country = last
    if len(parts) == 1:
        return country if fold(country) in BARE_COUNTRIES_FOLD else ""
    ctry, region = fold(country), parts[-2]
    if ctry in UK_REGIONS_FOLD:
        return country
    cr = _get_compiled_rules(rules)
    cities = cr.strip_cities_by_country.get(ctry)
    if cities and fold(region) in cities:
        return f"{parts[-3]}, {country}" if len(parts) >= 3 else country
    known = _KNOWN_REGION_MAPS.get(ctry)
    extra_known = cr.extra_region_states.get(ctry)
    reg_f = fold(region)
    if known and extra_known:
        has_known = True
        in_known = reg_f in known or reg_f in extra_known
    elif known:
        has_known = True
        in_known = reg_f in known
    elif extra_known:
        has_known = True
        in_known = reg_f in extra_known
    else:
        has_known = False
        in_known = False
    # "Town, Country" must not show the town. "Town, Region, Country" already names the region second.
    if in_known or (len(parts) >= 3 and not has_known):
        return f"{region}, {country}"
    return country


def check_living_pii_text(text: str, label: str, rules: dict | None = None) -> list[str]:
    if not text:
        return []
    errs: list[str] = []
    if "private_archive" in text.lower():
        errs.append(f"{label} references private_archive")
    if "@" in text and EMAIL_RE.search(text):
        errs.append(f"{label} contains email address")
    if _HAS_DIGIT_RE.search(text):
        if PHONE_RE.search(text):
            errs.append(f"{label} contains phone number")
        if ZIP_RE.search(text):
            errs.append(f"{label} contains ZIP code")
        if STREET_RE.search(text):
            errs.append(f"{label} contains street address")
        if MONTH_DAY_RE.search(text) or NUMERIC_DOB_RE.search(text):
            errs.append(f"{label} contains exact month/day date")
    elif MONTH_DAY_RE.search(text):
        errs.append(f"{label} contains exact month/day date")
    if HEALTH_RE.search(text):
        errs.append(f"{label} contains health/medical details")
    cr = _get_compiled_rules(rules)
    if "," in text:
        if TOWN_US_RE.search(text):
            errs.append(f"{label} contains US city/town + state")
        for ctry_orig, st_fold, rx in cr.extra_region_regexes:
            for m in rx.finditer(text):
                if fold(m.group(1)) not in st_fold:
                    words = m.group(1).split()
                    tail_ok = any(
                        fold(" ".join(words[i:])) in st_fold
                        and all(not w[0].isupper() for w in words[:i])
                        for i in range(1, len(words))
                    )
                    if not tail_ok:
                        errs.append(f"{label} contains {ctry_orig} city/town ({m.group(0)!r})")
    if cr.city_leak_re and cr.city_leak_re.search(text):
        errs.append(f"{label} contains city/town or local school name")
    return errs


def site_languages(site: dict | None) -> list[str]:
    """Return normalized enabled language codes from site.json (default ['en'])."""
    raw = (site or {}).get("languages")
    if not isinstance(raw, list) or not raw:
        return ["en"]
    codes = {str(item or "").strip().lower() for item in raw}
    out = ["en", "es"] if "es" in codes else ["en"]
    return out + sorted(c for c in codes if c not in out and c in available_locales())


LOCALES_DIR = pathlib.Path(__file__).resolve().parent / "locales"


def available_locales() -> frozenset[str]:
    """Language codes with a UI dictionary in locales/ (English and Spanish are built in)."""
    return frozenset(p.stem for p in LOCALES_DIR.glob("*.json"))


def spanish_enabled(site: dict | None) -> bool:
    """Return True when 'es' is explicitly enabled in site.json's languages list."""
    return "es" in site_languages(site)
