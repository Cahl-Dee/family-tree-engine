#!/usr/bin/env python3
"""SQLite + FTS5 local research index (`research.db`) for the family-tree repo.

Auto-rebuilds in ~150 ms only when any tracked data/log file changes; otherwise
opens in < 0.5 ms and serves full-text search, SQL analytics, graph traversals,
and cross-source reconciliation in < 1 ms (100x-300x faster than cold JSON scans).
"""
from __future__ import annotations

import datetime
import functools
import json
import os
import pathlib
import re
import sqlite3
import sys
import time
import unicodedata
from typing import Any

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))
import heritage
from privacy_rules import load_site_and_rules

ROOT = pathlib.Path(os.environ.get("FAMILY_TREE_DATA") or ".").resolve()
DB_PATH = ROOT / "research.db"
_SITE, _RULES = load_site_and_rules(ROOT)
_EXTRA_MD = list(_RULES.get("extra_markdown_files") or [])
SCHEMA_VERSION = "8"

TRACKED_FILES = [
    "people.json",
    "sources.json",
    "maternal_ancestors.json",
    "research_ledger.json",
    "ancestry/ancestry_trees_full.json",
    "ancestry/media_manifest.json",
    "SEARCH_LOG.md",
    "OPEN_QUESTIONS.md",
    *_EXTRA_MD,
]

YEAR_RE = re.compile(r"\b(1[4-9]\d{2}|20[0-2]\d)\b")
_YR_RE = re.compile(r"\d{3,4}")
_FTS_CLEAN_RE = re.compile(r"[^\w\s]")
_LOCAL_PATH_QUOTED_RE = re.compile(r"(?:documents|ancestry)/[^\"'<>)\n\r\\]+")
_LOCAL_PATH_TOKEN_RE = re.compile(r"(?:documents|ancestry)/[^\s\"'<>)\n\r\\,;]+")

COUNTRY_HINTS = [
    ("Italy", ("italy", "italia", "napoli", "naples", "roma", "rome", "sicily", "sicilia", "palermo", "calabria", "molise", "salerno", "latina", "campania", "tuscany", "toscana", "firenze", "florence", "lombardy", "lombardia", "milan", "milano", "venice", "venezia", "veneto", "puglia", "apulia", "bari", "piemonte", "piedmont", "torino", "turin", "liguria", "genova", "emilia-romagna", "bologna", "lazio", "abruzzo", "basilicata", "marche", "umbria", "sardegna", "sardinia", "friuli", "trentino", "catania", "messina", "two sicilies")),
    ("Australia", ("australia", "new south wales", "victoria", "queensland", "western australia", "south australia", "tasmania", "sydney", "melbourne", "brisbane", "perth", "adelaide", "hobart")),
    ("New Zealand", ("new zealand", "auckland", "wellington", "christchurch", "otago", "dunedin", "canterbury")),
    ("Ireland", ("ireland", "eire", "dublin", "cork", "galway", "kerry", "limerick", "belfast", "donegal", "mayo", "tipperary", "kilkenny", "waterford", "sligo")),
    ("United Kingdom", ("united kingdom", "england", "scotland", "wales", "london", "edinburgh", "glasgow", "manchester", "liverpool", "birmingham", "yorkshire", "kent", "cornwall", "devon", "cardiff")),
    ("Canada", ("canada", "ontario", "quebec", "british columbia", "alberta", "nova scotia", "manitoba", "toronto", "montreal", "vancouver", "halifax", "ottawa", "trois-rivieres", "nouveau-brunswick", "nouvelle-france", "new france", "acadie", "acadia", "bas-canada", "lower canada")),
    ("USA", ("new york", "brooklyn", "queens", "manhattan", "long island", "illinois", "new jersey", "florida", "california", "ohio", "connecticut", "massachusetts", "pennsylvania", "texas", "virginia", "michigan", "georgia", "alabama", "mississippi", "south carolina", "north carolina", "louisiana", "tennessee", "maryland", "arkansas", "kentucky", "usa", "united states", ", ny", ", il", ", nj", ", fl", ", ca", ", oh", ", ct", ", tx")),
    ("Austria", ("austria", "osterreich", "wien", "vienna", "graz", "salzburg", "linz", "innsbruck", "steiermark", "styria", "tirol", "tyrol", "karnten", "carinthia", "burgenland", "vorarlberg", "niederosterreich", "oberosterreich", "austria-hungary", "austro-hungarian", "bohemia", "moravia")),
    ("Germany", ("germany", "deutschland", "prussia", "preussen", "ostpreussen", "westpreussen", "schlesien", "pommern", "sachsen", "saxony", "bavaria", "bayern", "hesse", "brandenburg", "hannover", "braunschweig", "brunswick", "wolfenbuttel", "calvorde", "zobbenitz", "berlin", "munich", "munchen", "hamburg", "cologne", "koln")),
    ("Switzerland", ("switzerland", "schweiz", "suisse", "bern", "zurich", "basel", "geneva", "lucerne")),
    ("France", ("france", "paris", "lyon", "marseille", "bordeaux", "normandy", "brittany", "alsace", "lorraine")),
    ("Netherlands", ("netherlands", "holland", "amsterdam", "rotterdam", "utrecht", "friesland", "zeeland")),
    ("Poland", ("poland", "polska", "warsaw", "warszawa", "krakow", "gdansk", "galicia", "poznan", "posen", "silesia", "lodz", "wroclaw", "bialystok", "congress poland")),
    ("Ukraine", ("ukraine", "lviv", "lwow", "kyiv", "kiev", "odessa", "kharkiv", "czernowitz", "bukovina", "украина", "україна", "украіна", "урср", "київ", "киів", "киев", "львів", "харків", "одеса", "одесса")),
    ("Belarus", ("belarus", "minsk", "grodno", "brest", "беларусь", "білорусь", "мінськ", "минск")),
    ("Lithuania", ("lithuania", "vilnius", "vilna", "kaunas", "kovno")),
    ("Moldova", ("moldova", "kishinev", "chisinau", "bessarabia")),
    ("Russia", ("russia", "россия", "россииская империя", "moscow", "москва", "st. petersburg", "saint petersburg", "санкт-петербург", "leningrad", "ленинград", "petrograd", "stalingrad", "volgograd", "sverdlovsk", "yekaterinburg", "екатеринбург", "свердловская", "ussr", "ссср", "soviet union", "russian empire")),
    ("Hungary", ("hungary", "magyarorszag", "budapest")),
    ("Czech Republic", ("czech republic", "czechia", "cesko", "ceska republika", "prague", "praha")),
    ("Slovakia", ("slovakia", "bratislava")),
    ("Romania", ("romania", "bucharest", "bucuresti")),
    ("Spain", ("spain", "espana", "madrid", "barcelona", "andalusia", "catalonia", "valencia", "sevilla", "bilbao", "a coruna", "pontevedra")),
    ("Brazil", ("brazil", "brasil", "sao paulo", "rio de janeiro", "minas gerais", "bahia", "rio grande do sul", "porto alegre", "pernambuco", "recife", "parana", "curitiba", "ceara", "fortaleza", "salvador", "santa catarina", "goias", "para")),
    ("Portugal", ("portugal", "lisbon", "lisboa", "porto", "azores", "acores", "madeira")),
    ("Norway", ("norway", "norge", "oslo", "bergen", "trondheim", "trondelag", "stavanger", "telemark")),
    ("Sweden", ("sweden", "sverige", "stockholm", "gothenburg", "goteborg", "malmo", "skane", "smaland")),
    ("Denmark", ("denmark", "danmark", "copenhagen", "kobenhavn", "aarhus", "arhus", "jylland", "sjaelland", "fyn")),
    ("Finland", ("finland", "suomi", "helsinki", "grand duchy of finland", "turku", "tampere")),
    ("Iceland", ("iceland", "reykjavik")),
    ("Greece", ("greece", "ελλαδα", "ελλασ", "athens", "thessaloniki", "salonika", "θεσσαλονικη", "crete", "heraklion", "peloponnese")),
    ("Cyprus", ("cyprus", "κυπροσ", "nicosia", "limassol")),
    ("Serbia", ("serbia", "srbija", "belgrade", "yugoslavia")),
    ("Croatia", ("croatia", "hrvatska", "zagreb", "split", "dalmatia")),
    ("Bulgaria", ("bulgaria", "sofia", "plovdiv")),
    ("Turkey", ("turkey", "turkiye", "ottoman empire", "istanbul", "constantinople", "izmir", "smyrna", "ankara")),
    ("Lebanon", ("lebanon", "mount lebanon", "beirut", "bsharri", "لبنان", "بيروت")),
    ("Syria", ("syria", "ottoman syria", "damascus", "aleppo", "سوريا", "دمشق", "حلب")),
    ("Palestine", ("palestine", "ottoman palestine", "mandatory palestine", "jerusalem", "فلسطين", "القدس")),
    ("Egypt", ("egypt", "cairo", "alexandria", "dakahlia", "مصر", "القاهرة")),
    ("Iran", ("iran", "persia", "tehran", "isfahan", "shiraz", "ايران", "تهران")),
    ("Iraq", ("iraq", "baghdad", "basra", "mosul", "العراق", "بغداد")),
    ("Morocco", ("morocco", "casablanca", "rabat", "fez", "marrakech", "المغرب")),
    ("North Korea", ("north korea", "조선", "pyongyang", "평양", "hwanghae", "haeju")),
    ("South Korea", ("south korea", "korea", "joseon", "한국", "대한민국", "seoul", "서울", "busan", "pusan", "부산", "gyeonggi")),
    ("Vietnam", ("vietnam", "viet nam", "south vietnam", "north vietnam", "french indochina", "indochina", "cochinchina", "annam", "tonkin", "hanoi", "ha noi", "saigon", "sai gon", "ho chi minh", "da nang", "hue", "nghe an")),
    ("Mexico", ("mexico", "ciudad de mexico", "jalisco", "guadalajara", "monterrey", "oaxaca", "puebla", "veracruz", "guanajuato", "michoacan")),
    ("Argentina", ("argentina", "buenos aires", "cordoba", "rosario", "mendoza")),
    ("Colombia", ("colombia", "bogota", "medellin", "cali", "antioquia", "cartagena")),
    ("Peru", ("peru", "lima", "cusco", "arequipa")),
    ("Venezuela", ("venezuela", "caracas", "aragua", "anzoategui", "monagas", "sucre", "nueva esparta", "bolivar", "miranda", "zulia")),
    ("Pakistan", ("pakistan", "west pakistan", "lahore", "karachi", "sindh", "rawalpindi", "faisalabad", "lyallpur", "islamabad", "پاكستان", "لاہور", "كراچي")),
    ("Bangladesh", ("bangladesh", "east pakistan", "dhaka", "dacca", "chittagong", "sylhet", "বাংলাদেশ", "ঢাকা")),
    ("Sri Lanka", ("sri lanka", "ceylon", "colombo", "jaffna", "kandy")),
    ("Nepal", ("nepal", "kathmandu", "नेपाल")),
    ("India", ("india", "british india", "punjab", "maharashtra", "gujarat", "tamil nadu", "kerala", "bengal", "karnataka", "delhi", "mumbai", "bombay", "kolkata", "calcutta", "chennai", "madras", "hyderabad", "pune", "भारत", "मुंबई", "दिल्ली", "कोलकाता", "महाराष्ट्र", "पश्चिम बंगाल", "ভারত", "কলকাতা", "இந்தியா", "தமிழ்நாடு", "சென்னை")),
    ("Taiwan", ("taiwan", "taipei", "kaohsiung", "tainan", "formosa", "台湾", "台灣", "臺灣", "台北", "臺北", "新竹", "高雄")),
    ("Singapore", ("singapore",)),
    ("Israel", ("israel", "ישראל", "ארץ ישראל", "tel aviv", "תל אביב", "haifa", "חיפה", "ירושלים")),
    ("Armenia", ("armenia", "հայաստան", "yerevan", "երևան", "армения", "ереван")),
    ("Georgia", ("georgia", "საქართველო", "tbilisi", "თბილისი", "tiflis", "batumi", "kutaisi", "грузия", "тбилиси")),
    ("Azerbaijan", ("azerbaijan", "azərbaycan", "baku", "baki", "азербайджан", "баку")),
    ("Kazakhstan", ("kazakhstan", "қазақстан", "almaty", "алматы")),
    ("Uzbekistan", ("uzbekistan", "ozbekiston", "ўзбекистон", "tashkent", "toshkent", "ташкент")),
    ("Indonesia", ("indonesia", "dutch east indies", "batavia", "jakarta", "surabaya", "java")),
    ("Thailand", ("thailand", "siam", "bangkok", "ประเทศไทย", "กรุงเทพมหานคร")),
    ("Malaysia", ("malaysia", "malaya", "penang", "kuala lumpur", "malacca", "melaka", "sarawak", "sabah")),
    ("Myanmar", ("myanmar", "burma", "rangoon", "yangon")),
    ("Cambodia", ("cambodia", "phnom penh")),
    ("Ethiopia", ("ethiopia", "abyssinia", "addis ababa", "ኢትዮጵያ", "አዲስ አበባ")),
    ("Eritrea", ("eritrea", "asmara")),
    ("Somalia", ("somalia", "mogadishu")),
    ("South Africa", ("south africa", "suid-afrika", "cape town", "kaapstad", "johannesburg", "pretoria", "natal", "transvaal", "durban")),
    ("New Zealand", ("new zealand", "aotearoa", "auckland", "wellington", "christchurch", "rotorua")),
    ("Samoa", ("samoa", "apia")),
    ("Tonga", ("tonga", "nukualofa")),
    ("Fiji", ("fiji", "suva")),
    ("China", ("china", "guangdong", "guangzhou", "canton", "fujian", "xiamen", "amoy", "shanghai", "beijing", "hong kong", "macau", "macao", "taishan", "toishan", "hoisan", "chaozhou", "teochew", "hainan", "zhejiang", "中国", "中國", "北京", "上海", "广东", "廣東", "台山", "福建", "廈門", "厦门", "香港", "澳門", "澳门")),
    ("Japan", ("japan", "tokyo", "edo", "kyoto", "osaka", "hokkaido", "gifu", "kanagawa", "fukuoka", "nagasaki", "hiroshima", "okinawa", "ryukyu", "日本", "東京", "大阪", "京都", "広島", "沖縄", "北海道")),
    ("Philippines", ("philippines", "philippine islands", "filipinas", "manila", "cebu", "luzon", "iloilo", "davao", "quezon", "cavite", "bulacan", "pampanga", "batangas", "laguna", "ilocos", "pangasinan", "negros", "visayas", "mindanao", "baguio", "zamboanga")),
    ("South Africa", ("south africa", "cape town", "johannesburg", "natal", "transvaal", "durban")),
] + [(k, tuple(v)) for k, v in (_RULES.get("research_country_hints") or {}).items()]


def local_source_exists(path: str) -> bool:
    """Return whether a public, contained source path names an existing file."""
    if (not isinstance(path, str) or not path.startswith(("documents/", "ancestry/"))
            or "private_archive" in path.lower()):
        return False
    if ".." in pathlib.PurePosixPath(path).parts:
        return False
    resolved = (ROOT / path).resolve()
    public_root = (ROOT / path.split("/", 1)[0]).resolve()
    return public_root.is_relative_to(ROOT) and resolved.is_relative_to(public_root) and resolved.is_file()


_FOLD_EXTRA = str.maketrans({
    "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ð": "d", "Ð": "d",
    "ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "þ": "th", "Þ": "th", "ı": "i",
    "أ": "ا", "إ": "ا", "آ": "ا", "ی": "ي", "ک": "ك",
    "\u02bb": "", "\u02bc": "",
})


def _is_strip_mark(c: str) -> bool:
    o = ord(c)
    return (0x0300 <= o <= 0x036F) or (0x0591 <= o <= 0x05C7) or (0x064B <= o <= 0x065F) or o == 0x0670


def fold(text: str | None) -> str:
    if not text:
        return ""
    s = str(text)
    if s.isascii():
        return s.lower()
    s = s.casefold().translate(_FOLD_EXTRA)
    # Preserve Ukrainian 'ї' (U+0457) across NFKD so folded queries match SQLite unicode61 tokens
    has_yi = "\u0457" in s
    if has_yi:
        s = s.replace("\u0457", "\ue000")
    nfkd = unicodedata.normalize("NFKD", s)
    stripped = "".join(c for c in nfkd if not _is_strip_mark(c))
    out = unicodedata.normalize("NFC", stripped)
    return out.replace("\ue000", "\u0457") if has_yi else out


_WAREKI_BASE = {"明治": 1867, "大正": 1911, "昭和": 1925, "平成": 1988, "令和": 2018}
_WAREKI_RE = re.compile(r"(明治|大正|昭和|平成|令和)\s*(元|\d{1,2})\s*年")
_THAI_DIGITS_RI = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
_THAI_BE_RE = re.compile(r"(?:พ\.ศ\.|B\.?E\.?)\s*(2[456]\d{2})|(?:มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม|ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.)\s*(2[456]\d{2})", re.I)
_CJK_YEAR_RE = re.compile(r"(?<!\d)(1[0-9]{3}|20[0-9]{2})\s*年")


def extract_year(text: str | None) -> int | None:
    if not text:
        return None
    s = str(text)
    if any("\u0e50" <= c <= "\u0e59" for c in s):
        s = s.translate(_THAI_DIGITS_RI)
    mw = _WAREKI_RE.search(s)
    if mw:
        return _WAREKI_BASE[mw.group(1)] + (1 if mw.group(2) == "元" else int(mw.group(2)))
    mt = _THAI_BE_RE.search(s)
    if mt:
        return int(mt.group(1) or mt.group(2)) - 543
    m = YEAR_RE.search(s) or _CJK_YEAR_RE.search(s)
    if m:
        return int(m.group(1))
    m4 = _YR_RE.findall(s)
    if m4:
        y = int(m4[-1])
        if 5000 <= y <= 5999:
            return y - 3760
    return None


def _yr(s: str | None) -> int | None:
    if not s:
        return None
    if any("\u0e50" <= c <= "\u0e59" for c in s):
        s = s.translate(_THAI_DIGITS_RI)
    mw = _WAREKI_RE.search(s)
    if mw:
        return _WAREKI_BASE[mw.group(1)] + (1 if mw.group(2) == "元" else int(mw.group(2)))
    mt = _THAI_BE_RE.search(s)
    if mt:
        return int(mt.group(1) or mt.group(2)) - 543
    m = _YR_RE.findall(s)
    if not m:
        return None
    y = int(m[-1])
    return y - 3760 if 5000 <= y <= 5999 else y


def is_child_person(p: dict[str, Any], _cur_year: int | None = None) -> bool:
    """Match explorer.py _is_child(p): born within 13 years, under13 flag when born is absent, or living gen<=0 without born year and not adult."""
    if p.get("died") or p.get("adult"):
        return False
    y = _yr(p.get("born"))
    if y:
        yr_now = _cur_year if _cur_year is not None else datetime.date.today().year
        return yr_now - y <= 13
    if p.get("under13"):
        return True
    return bool(p.get("living")) and p.get("gen", 1) <= 0


_COUNTRY_ALIASES: dict[str, str] = {
    "usa": "USA",
    "u.s.a.": "USA",
    "u.s.": "USA",
    "us": "USA",
    "united states": "USA",
    "united states of america": "USA",
    "united kingdom": "United Kingdom",
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "england": "United Kingdom",
    "scotland": "United Kingdom",
    "wales": "United Kingdom",
    "northern ireland": "United Kingdom",
    "great britain": "United Kingdom",
    "ireland": "Ireland",
    "eire": "Ireland",
    "republic of ireland": "Ireland",
    "australia": "Australia",
    "new zealand": "New Zealand",
    "canada": "Canada",
    "nouvelle-france": "Canada",
    "new france": "Canada",
    "acadie": "Canada",
    "acadia": "Canada",
    "bas-canada": "Canada",
    "lower canada": "Canada",
    "italy": "Italy",
    "italia": "Italy",
    "kingdom of italy": "Italy",
    "kingdom of naples": "Italy",
    "kingdom of the two sicilies": "Italy",
    "two sicilies": "Italy",
    "austria": "Austria",
    "osterreich": "Austria",
    "austria-hungary": "Austria",
    "austro-hungarian empire": "Austria",
    "germany": "Germany",
    "deutschland": "Germany",
    "prussia": "Germany",
    "duchy of braunschweig": "Germany",
    "braunschweig": "Germany",
    "brunswick": "Germany",
    "switzerland": "Switzerland",
    "schweiz": "Switzerland",
    "suisse": "Switzerland",
    "france": "France",
    "netherlands": "Netherlands",
    "the netherlands": "Netherlands",
    "holland": "Netherlands",
    "spain": "Spain",
    "espana": "Spain",
    "portugal": "Portugal",
    "poland": "Poland",
    "polska": "Poland",
    "ukraine": "Ukraine",
    "belarus": "Belarus",
    "lithuania": "Lithuania",
    "russia": "Russia",
    "россия": "Russia",
    "ussr": "Russia",
    "ссср": "Russia",
    "soviet union": "Russia",
    "russian empire": "Russia",
    "hungary": "Hungary",
    "czech republic": "Czech Republic",
    "czechia": "Czech Republic",
    "slovakia": "Slovakia",
    "romania": "Romania",
    "norway": "Norway",
    "norge": "Norway",
    "sweden": "Sweden",
    "sverige": "Sweden",
    "denmark": "Denmark",
    "danmark": "Denmark",
    "finland": "Finland",
    "suomi": "Finland",
    "grand duchy of finland": "Finland",
    "iceland": "Iceland",
    "island": "Iceland",
    "greece": "Greece",
    "ελλαδα": "Greece",
    "ελλασ": "Greece",
    "cyprus": "Cyprus",
    "κυπροσ": "Cyprus",
    "serbia": "Serbia",
    "srbija": "Serbia",
    "yugoslavia": "Serbia",
    "croatia": "Croatia",
    "hrvatska": "Croatia",
    "bulgaria": "Bulgaria",
    "austrian empire": "Austria",
    "turkey": "Turkey",
    "turkiye": "Turkey",
    "ottoman empire": "Turkey",
    "lebanon": "Lebanon",
    "لبنان": "Lebanon",
    "syria": "Syria",
    "سوريا": "Syria",
    "ottoman syria": "Syria",
    "palestine": "Palestine",
    "فلسطين": "Palestine",
    "ottoman palestine": "Palestine",
    "mandatory palestine": "Palestine",
    "egypt": "Egypt",
    "مصر": "Egypt",
    "iran": "Iran",
    "persia": "Iran",
    "ايران": "Iran",
    "iraq": "Iraq",
    "العراق": "Iraq",
    "morocco": "Morocco",
    "المغرب": "Morocco",
    "south korea": "South Korea",
    "korea": "South Korea",
    "joseon": "South Korea",
    "한국": "South Korea",
    "대한민국": "South Korea",
    "north korea": "North Korea",
    "조선": "North Korea",
    "vietnam": "Vietnam",
    "viet nam": "Vietnam",
    "south vietnam": "Vietnam",
    "north vietnam": "Vietnam",
    "french indochina": "Vietnam",
    "indochina": "Vietnam",
    "cochinchina": "Vietnam",
    "annam": "Vietnam",
    "tonkin": "Vietnam",
    "puerto rico": "Puerto Rico",
    "dominican republic": "Dominican Republic",
    "republica dominicana": "Dominican Republic",
    "mexico": "Mexico",
    "brazil": "Brazil",
    "brasil": "Brazil",
    "argentina": "Argentina",
    "colombia": "Colombia",
    "peru": "Peru",
    "venezuela": "Venezuela",
    "india": "India",
    "british india": "India",
    "भारत": "India",
    "ভারত": "India",
    "இந்தியா": "India",
    "pakistan": "Pakistan",
    "west pakistan": "Pakistan",
    "پاكستان": "Pakistan",
    "bangladesh": "Bangladesh",
    "east pakistan": "Bangladesh",
    "বাংলাদেশ": "Bangladesh",
    "sri lanka": "Sri Lanka",
    "ceylon": "Sri Lanka",
    "nepal": "Nepal",
    "taiwan": "Taiwan",
    "台湾": "Taiwan",
    "台灣": "Taiwan",
    "臺灣": "Taiwan",
    "singapore": "Singapore",
    "malaysia": "Malaysia",
    "japan": "Japan",
    "日本": "Japan",
    "ryukyu kingdom": "Japan",
    "china": "China",
    "中国": "China",
    "中國": "China",
    "hong kong": "China",
    "香港": "China",
    "macau": "China",
    "macao": "China",
    "澳門": "China",
    "澳门": "China",
    "россииская империя": "Russia",
    "украіна": "Ukraine",
    "украина": "Ukraine",
    "урср": "Ukraine",
    "білорусь": "Belarus",
    "беларусь": "Belarus",
    "philippines": "Philippines",
    "philippine islands": "Philippines",
    "filipinas": "Philippines",
    "islas filipinas": "Philippines",
    "south africa": "South Africa",
    "suid-afrika": "South Africa",
    "transvaal": "South Africa",
    "dutch east indies": "Indonesia",
    "siam": "Thailand",
    "ประเทศไทย": "Thailand",
    "malaya": "Malaysia",
    "burma": "Myanmar",
    "israel": "Israel",
    "ישראל": "Israel",
    "ארץ ישראל": "Israel",
    "bessarabia": "Moldova",
    "bukovina": "Ukraine",
    "հայաստան": "Armenia",
    "армения": "Armenia",
    "საქართველო": "Georgia",
    "грузия": "Georgia",
    "қазақстан": "Kazakhstan",
    "ўзбекистон": "Uzbekistan",
    "ozbekiston": "Uzbekistan",
    "azərbaycan": "Azerbaijan",
    "азербайджан": "Azerbaijan",
    "ኢትዮጵያ": "Ethiopia",
    "aotearoa": "New Zealand",
    "kingdom of hawaii": "USA",
    "indian territory": "USA",
    "cesko": "Czech Republic",
    "ceska republika": "Czech Republic",
    "magyarorszag": "Hungary",
}

def _load_gz_country_map() -> dict[str, str]:
    gz_path = ENGINE_ROOT / "gazetteer.json"
    if not gz_path.exists():
        return {}
    try:
        raw = json.loads(gz_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict[str, str] = {}
    for name in raw.get("countries", ()):
        out[fold(name)] = name
    for name in raw.get("admin1", ()):
        out.setdefault(fold(name), name)
    for alias, target in raw.get("country_aliases", {}).items():
        out.setdefault(fold(alias), target)
    return out


_GZ_COUNTRY_MAP = _load_gz_country_map()
from privacy_rules import US_ST_FOLD as _US_ST_FOLD  # noqa: E402

_CJK_HINT_RE = re.compile(r"[\u0e00-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff]")
_COUNTRY_HINT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        country,
        re.compile(
            "|".join(
                re.escape(n) if _CJK_HINT_RE.search(n) else ((r"(?<!\w)" if n[0].isalnum() else "") + re.escape(n) + r"(?!\w)")
                for n in needles
            )
        ),
    )
    for country, needles in COUNTRY_HINTS
    if needles
]


_AMBIGUOUS_HISTORICAL_TAILS = frozenset({"ottoman empire", "ottoman syria", "russian empire", "korea", "joseon", "british india"})
_CAUCASUS_GE_HINTS = frozenset({
    "tbilisi", "batumi", "kutaisi", "rustavi", "gori", "sukhumi", "zugdidi", "telavi", "poti",
    "adjara", "imereti", "kakheti", "abkhazia", "samegrelo", "guria", "kartli", "caucasus", "tiflis",
})


@functools.lru_cache(maxsize=4096)
def infer_country(place: str | None) -> str:
    fp = fold(place)
    if not fp:
        return ""
    # 1. Check trailing comma-separated country token first (prevents e.g. "London, Ontario, Canada" -> UK,
    #    "Port of Spain, Trinidad and Tobago" -> Spain, and covers all 50 US states & all world countries).
    parts = [seg.strip() for seg in re.split(r"[,،、，]", fp) if seg.strip()]
    if parts:
        last = parts[-1]
        if last == "georgia" and (len(parts) == 1 or any(p in _CAUCASUS_GE_HINTS for p in parts[:-1])):
            return "Georgia"
        if last in _AMBIGUOUS_HISTORICAL_TAILS and len(parts) >= 2:
            prefix = ", ".join(parts[:-1])
            for country, pat in _COUNTRY_HINT_PATTERNS:
                if pat.search(prefix):
                    return country
        if last in _COUNTRY_ALIASES:
            return _COUNTRY_ALIASES[last]
        if last in _US_ST_FOLD:
            return "USA"
        gz_hit = _GZ_COUNTRY_MAP.get(last)
        if gz_hit:
            return _COUNTRY_ALIASES.get(fold(gz_hit), gz_hit)
    # 2. Fall back to word-boundary region/city hints (prevents e.g. "kent" in "kentucky", "usa" in "lausanne", ", il" in "iloilo")
    for country, pat in _COUNTRY_HINT_PATTERNS:
        if pat.search(fp):
            return country
    return "Other"


def extract_domain(url: str | None) -> str:
    if not url or not url.startswith("http"):
        return ""
    idx = url.find("://")
    if idx < 0:
        return ""
    rest = url[idx + 3 :]
    # Slice up to first '/', '?', or '#'
    end = len(rest)
    for sep in ("/", "?", "#"):
        pos = rest.find(sep)
        if 0 <= pos < end:
            end = pos
    host = rest[:end].lower()
    return host[4:] if host.startswith("www.") else host


def _scan_dir_fingerprint(root_dir: pathlib.Path) -> tuple[int, int]:
    """Fast os.scandir walk returning (max_dir_mtime_ns, file_count)."""
    count = 0
    max_mtime = 0
    stack = [str(root_dir)]
    while stack:
        cur = stack.pop()
        try:
            st = os.stat(cur)
            if st.st_mtime_ns > max_mtime:
                max_mtime = st.st_mtime_ns
            with os.scandir(cur) as it:
                for entry in it:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    else:
                        count += 1
        except OSError:
            continue
    return max_mtime, count


def current_fingerprints() -> dict[str, str]:
    fps: dict[str, str] = {"__schema__": SCHEMA_VERSION}
    for rel in TRACKED_FILES:
        p = ROOT / rel
        try:
            st = p.stat()
            fps[rel] = f"{st.st_mtime_ns}:{st.st_size}"
        except OSError:
            fps[rel] = "missing"
    # Lightweight directory fingerprint for documents/
    doc_dir = ROOT / "documents"
    if doc_dir.exists():
        max_mtime, count = _scan_dir_fingerprint(doc_dir)
        fps["documents/"] = f"{max_mtime}:{count}"
    return fps


def is_stale(con: sqlite3.Connection) -> bool:
    try:
        rows = dict(con.execute("SELECT key, val FROM meta WHERE key != '__spelling_variants__'").fetchall())
    except sqlite3.Error:
        return True
    return rows != current_fingerprints()


def compute_lineages(people: list[dict]) -> tuple[set[str], dict[str, str]]:
    """Classify direct ancestors of configured root people and assign branch lineages in O(N + E)."""
    by = {p["id"]: p for p in people}
    idx_of = {p["id"]: i for i, p in enumerate(people)}
    direct: set[str] = set()
    lineage: dict[str, str] = {}

    seeds = [tuple(x) for x in (_RULES.get("lineage_seeds") or [])]
    direct_roots = list(_RULES.get("direct_roots") or _SITE.get("root_ids") or [])
    if not direct_roots and people:
        direct_roots = [people[0]["id"]]
    frontier = [rid for rid in direct_roots if rid in by]
    while frontier:
        cur = frontier.pop()
        for r in by[cur].get("parents", []):
            pid = r["id"]
            if pid in by and pid not in direct:
                direct.add(pid)
                frontier.append(pid)

    # Propagate lineage UP (ancestors) first
    for root_id, tag in seeds:
        if root_id not in by:
            continue
        q = [root_id]
        while q:
            cur = q.pop()
            if cur in lineage:
                continue
            lineage[cur] = tag
            for r in by[cur].get("parents", []):
                pid = r["id"]
                if pid in by and pid not in lineage:
                    q.append(pid)

    if not lineage:
        return direct, lineage

    # Build reverse adjacency for O(N + E) downward/lateral propagation preserving exact wave order
    neighbors_of: dict[str, list[str]] = {}
    for p in people:
        pid = p["id"]
        for r in p.get("parents", []):
            neighbors_of.setdefault(r["id"], []).append(pid)
        for sid in p.get("siblings", []):
            neighbors_of.setdefault(sid, []).append(pid)
        for r in p.get("spouses", []):
            neighbors_of.setdefault(r["id"], []).append(pid)

    candidates: set[str] = set()
    for assigned_id in lineage:
        for nb in neighbors_of.get(assigned_id, ()):
            if nb not in lineage:
                candidates.add(nb)

    while candidates:
        ordered = sorted(candidates, key=idx_of.__getitem__)
        candidates.clear()
        for pid in ordered:
            if pid in lineage:
                continue
            p = by[pid]
            tag = None
            for r in p.get("parents", []):
                t = lineage.get(r["id"])
                if t is not None:
                    tag = t
                    break
            if tag is None:
                for sid in p.get("siblings", []):
                    t = lineage.get(sid)
                    if t is not None:
                        tag = t
                        break
            if tag is None:
                for r in p.get("spouses", []):
                    t = lineage.get(r["id"])
                    if t is not None:
                        tag = t
                        break
            if tag is not None:
                lineage[pid] = tag
                for nb in neighbors_of.get(pid, ()):
                    if nb not in lineage:
                        candidates.add(nb)

    return direct, lineage


def _open_read_connection(db_path: pathlib.Path) -> sqlite3.Connection:
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-32768")
    con.execute("PRAGMA mmap_size=268435456")
    return con


def _collect_doc_files(doc_dir: pathlib.Path, root_str: str) -> list[tuple[str, str, str]]:
    """Fast os.scandir walk returning sorted list of (rel_path, parent_rel, stem)."""
    out: list[tuple[str, str, str]] = []
    prefix_len = len(root_str) + 1
    stack = [str(doc_dir)]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        rel = entry.path[prefix_len:]
                        parent_rel = cur[prefix_len:]
                        stem = os.path.splitext(entry.name)[0]
                        out.append((rel, parent_rel, stem))
        except OSError:
            continue
    out.sort(key=lambda x: x[0])
    return out


def rebuild_index(db_path: pathlib.Path = DB_PATH) -> tuple[sqlite3.Connection, float]:
    t0 = time.perf_counter()
    tmp_path = db_path.with_name(f"{db_path.name}.{os.getpid()}.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    con = sqlite3.connect(tmp_path)
    con.execute("PRAGMA page_size=8192")
    con.execute("PRAGMA journal_mode=OFF")
    con.execute("PRAGMA synchronous=OFF")
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("PRAGMA cache_size=-65536")
    con.execute("PRAGMA locking_mode=EXCLUSIVE")

    # Create tables first without secondary indexes so bulk inserts build B-trees in one pass at the end.
    con.executescript(
        """
        CREATE TABLE meta (key TEXT PRIMARY KEY, val TEXT);

        CREATE TABLE people (
            id TEXT PRIMARY KEY,
            name TEXT,
            name_fold TEXT,
            name_suffix6 TEXT,
            gen INTEGER,
            born TEXT,
            born_year INTEGER,
            birthplace TEXT,
            birth_country TEXT,
            died TEXT,
            died_year INTEGER,
            buried TEXT,
            living INTEGER,
            under13 INTEGER,
            is_child INTEGER,
            is_direct INTEGER,
            lineage TEXT,
            parent_count INTEGER,
            confirmed_parents INTEGER,
            probable_parents INTEGER,
            child_count INTEGER,
            spouse_count INTEGER,
            source_count INTEGER,
            local_source_count INTEGER,
            note_count INTEGER,
            career_count INTEGER,
            news_count INTEGER,
            raw_json TEXT
        );

        CREATE TABLE relations (
            src_id TEXT,
            dst_id TEXT,
            rel_type TEXT,
            status TEXT,
            divorced INTEGER
        );

        CREATE TABLE aliases (
            person_id TEXT,
            alias_name TEXT,
            alias_fold TEXT,
            where_recorded TEXT
        );

        CREATE TABLE person_tags (
            person_id TEXT,
            tag TEXT
        );

        CREATE TABLE person_attributes (
            person_id TEXT,
            attr_key TEXT,
            attr_value TEXT,
            source_id TEXT
        );

        CREATE TABLE person_careers (
            person_id TEXT,
            role TEXT,
            org TEXT,
            years TEXT,
            place TEXT,
            summary TEXT,
            source_id TEXT,
            confidence TEXT
        );

        CREATE TABLE person_news (
            person_id TEXT,
            title TEXT,
            publication TEXT,
            date TEXT,
            url TEXT,
            summary TEXT,
            source_id TEXT,
            confidence TEXT
        );

        CREATE TABLE sources (
            id TEXT PRIMARY KEY,
            title TEXT,
            url TEXT,
            local_file TEXT,
            domain TEXT,
            is_local INTEGER,
            local_exists INTEGER,
            ref_count INTEGER,
            shows_child INTEGER
        );

        CREATE TABLE person_sources (
            person_id TEXT,
            source_id TEXT
        );

        CREATE TABLE maternal_profiles (
            id TEXT PRIMARY KEY,
            name TEXT,
            name_fold TEXT,
            gen INTEGER,
            dates TEXT,
            born_year INTEGER,
            died_year INTEGER,
            place TEXT,
            in_people_json INTEGER
        );

        CREATE TABLE ancestry_profiles (
            tree TEXT,
            pid TEXT,
            name TEXT,
            name_fold TEXT,
            name_suffix6 TEXT,
            gen INTEGER,
            birth_date TEXT,
            birth_year INTEGER,
            birth_place TEXT,
            death_date TEXT,
            death_year INTEGER,
            death_place TEXT
        );

        CREATE TABLE local_files (
            path TEXT PRIMARY KEY,
            folder TEXT,
            bucket TEXT,
            tree TEXT,
            person_hint TEXT,
            person_hint_norm TEXT,
            title_hint TEXT,
            is_referenced INTEGER
        );

        CREATE TABLE ledger_ruled_out (
            id INTEGER PRIMARY KEY,
            name TEXT,
            branch TEXT,
            reason TEXT,
            keywords TEXT
        );

        CREATE TABLE ledger_archives (
            id INTEGER PRIMARY KEY,
            archive TEXT,
            branch TEXT,
            target TEXT,
            status TEXT,
            gap_or_next TEXT
        );

        CREATE TABLE ledger_checked_news_careers (
            person_id TEXT PRIMARY KEY,
            checked TEXT,
            tier TEXT,
            status TEXT,
            notes TEXT
        );

        CREATE TABLE log_lines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file TEXT,
            line_no INTEGER,
            heading TEXT,
            text TEXT
        );

        CREATE VIRTUAL TABLE fts_all USING fts5(
            entity_type UNINDEXED,
            entity_id UNINDEXED,
            title,
            body,
            extra UNINDEXED,
            folded,
            tokenize = 'unicode61 remove_diacritics 2'
        );
        """
    )

    def load_j(rel: str, default: Any):
        p = ROOT / rel
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

    people_path = ROOT / "people.json"
    if people_path.exists():
        people_raw_all = people_path.read_text(encoding="utf-8")
        people: list[dict] = json.loads(people_raw_all)
    else:
        people_raw_all = ""
        people = []

    sources: dict[str, dict] = load_j("sources.json", {})
    maternal: dict[str, dict] = load_j("maternal_ancestors.json", {}).get("people", {})
    ledger: dict[str, Any] = load_j("research_ledger.json", {})
    anc_trees: dict[str, Any] = load_j("ancestry/ancestry_trees_full.json", {}).get("trees", {})
    media_manifest: dict[str, Any] = load_j("ancestry/media_manifest.json", {})

    direct_set, lineage_map = compute_lineages(people)
    child_counts: dict[str, int] = {}
    src_ref_counts: dict[str, int] = {}
    for p in people:
        for r in p.get("parents", ()):
            rid = r["id"]
            child_counts[rid] = child_counts.get(rid, 0) + 1
        for sid in p.get("sources", ()):
            src_ref_counts[sid] = src_ref_counts.get(sid, 0) + 1

    fts_rows: list[tuple[str, str, str, str, str]] = []
    root_str = str(ROOT)
    cur_year = datetime.date.today().year

    # 1. Sources
    src_rows = []
    referenced_paths: set[str] = set()
    local_source_ids: set[str] = set()
    for sid, s in sources.items():
        u = s.get("url") or ""
        lf = s.get("local_file") or ""
        local_paths = [path for path in (u, lf) if local_source_exists(path)]
        is_local = local_exists = int(bool(local_paths))
        if local_paths:
            referenced_paths.update(local_paths)
            local_source_ids.add(sid)
        dom = extract_domain(u)
        title = s.get("title", "")
        src_rows.append((
            sid,
            title,
            u,
            lf,
            dom,
            is_local,
            local_exists,
            src_ref_counts.get(sid, 0),
            1 if s.get("shows_child") else 0,
        ))
        fts_rows.append(("source", sid, f"{sid} {title}", u, "LOCAL" if is_local else ("EXT" if u else "NO-URL")))
    if src_rows:
        con.executemany("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?)", src_rows)

    # Extract all inline local file references from people.json in O(len(raw)) instead of O(N_files * len(raw))
    if people_raw_all:
        referenced_paths.update(_LOCAL_PATH_QUOTED_RE.findall(people_raw_all))
        for m in _LOCAL_PATH_TOKEN_RE.findall(people_raw_all):
            referenced_paths.add(m.rstrip(".,;:"))

    # 2. People + relations + aliases + tags + attributes
    people_rows = []
    rel_rows = []
    alias_rows = []
    tag_rows = []
    attr_rows = []
    career_rows = []
    news_rows = []
    ps_rows = []
    people_ids: set[str] = set()
    _dumps = json.dumps
    _fold = fold
    _extract_year = extract_year
    _infer_country = infer_country

    for p in people:
        pid = p["id"]
        people_ids.add(pid)
        name = p.get("name", "")
        name_fold = _fold(name)
        born = p.get("born", "")
        birthplace = p.get("birthplace", "")
        died = p.get("died", "")
        buried = p.get("buried", "")
        parents = p.get("parents", ())
        spouses = p.get("spouses", ())
        siblings = p.get("siblings", ())
        sids = p.get("sources", ())
        local_cnt = sum(1 for sid in sids if sid in local_source_ids) if sids else 0

        raw_notes = p.get("notes") or ()
        raw_pub_notes = p.get("public_notes")
        if raw_pub_notes:
            seen_n = set(raw_notes)
            notes = list(raw_notes) + [n for n in raw_pub_notes if n not in seen_n]
        else:
            notes = raw_notes

        confirmed_p = 0
        probable_p = 0
        for r in parents:
            st = r.get("status", "")
            if st == "confirmed":
                confirmed_p += 1
            elif st == "probable":
                probable_p += 1
            rel_rows.append((pid, r["id"], "parent", st, 0))
        for r in spouses:
            rel_rows.append((pid, r["id"], "spouse", r.get("status", ""), 1 if r.get("divorced") else 0))
        for sib in siblings:
            rel_rows.append((pid, sib, "sibling", "confirmed", 0))
        for sid in sids:
            ps_rows.append((pid, sid))

        careers = p.get("careers") or ()
        news = p.get("news") or ()
        lin = lineage_map.get(pid, "other")

        people_rows.append((
            pid,
            name,
            name_fold,
            name_fold[-6:],
            p.get("gen"),
            born,
            _extract_year(born),
            birthplace,
            _infer_country(birthplace),
            died,
            _extract_year(died),
            buried,
            1 if p.get("living") else 0,
            1 if p.get("under13") else 0,
            1 if is_child_person(p, cur_year) else 0,
            1 if pid in direct_set else 0,
            lin,
            len(parents),
            confirmed_p,
            probable_p,
            child_counts.get(pid, 0),
            len(spouses),
            len(sids),
            local_cnt,
            len(notes),
            len(careers),
            len(news),
            _dumps(p, ensure_ascii=False, separators=(",", ":")),
        ))

        alias_texts = []
        other_names = p.get("other_names")
        if other_names:
            for on in other_names:
                an = on.get("name", "")
                aw = on.get("where", "")
                alias_rows.append((pid, an, _fold(an), aw))
                alias_texts.append(f"{an} {aw}")
        extra_words = heritage.search_text(p)
        if extra_words:
            alias_texts.append(extra_words)
            nn = heritage.native_name(p)
            if nn:
                alias_rows.append((pid, nn["t"], _fold(nn["t"]), "native name"))

        tags = p.get("tags")
        if tags:
            for tag in tags:
                tag_rows.append((pid, str(tag)))

        attr_texts = []
        attrs = p.get("attributes")
        if isinstance(attrs, dict) and attrs:
            for k, v in attrs.items():
                ks = str(k)
                if isinstance(v, list):
                    for item in v:
                        if isinstance(item, dict):
                            val = str(item.get("value", ""))
                            src = str(item.get("source", ""))
                        else:
                            val, src = str(item), ""
                        attr_rows.append((pid, ks, val, src))
                        attr_texts.append(f"{ks}: {val}")
                else:
                    vs = str(v)
                    attr_rows.append((pid, ks, vs, ""))
                    attr_texts.append(f"{ks}: {vs}")

        career_texts = []
        for c in careers:
            c_role = c.get("role", "")
            c_org = c.get("org", "")
            c_yrs = c.get("years", "")
            c_pl = c.get("place", "")
            c_sum = c.get("summary", "")
            career_rows.append((pid, c_role, c_org, c_yrs, c_pl, c_sum, c.get("source", ""), c.get("confidence", "")))
            career_texts.append(" ".join(filter(None, (c_role, c_org, c_yrs, c_pl, c_sum))))

        news_texts = []
        for nw in news:
            n_title = nw.get("title", "")
            n_pub = nw.get("publication", "")
            n_date = nw.get("date", "")
            n_sum = nw.get("summary", "")
            news_rows.append((pid, n_title, n_pub, n_date, nw.get("url", ""), n_sum, nw.get("source", ""), nw.get("confidence", "")))
            news_texts.append(" ".join(filter(None, (n_title, n_pub, n_date, n_sum))))

        body_parts = []
        if born:
            body_parts.append(born)
        if birthplace:
            body_parts.append(birthplace)
        if died:
            body_parts.append(died)
        if buried:
            body_parts.append(buried)
        if alias_texts:
            body_parts.append(" ".join(alias_texts))
        if tags:
            body_parts.append(" ".join(tags))
        if attr_texts:
            body_parts.append(" ".join(attr_texts))
        if career_texts:
            body_parts.append(" ".join(career_texts))
        if news_texts:
            body_parts.append(" ".join(news_texts))
        if notes:
            body_parts.append(" ".join(notes))

        extra = f"Gen {p.get('gen', '?')} | {lin}"
        fts_rows.append(("person", pid, f"{pid} {name}", " | ".join(body_parts), extra))

    if people_rows:
        con.executemany("INSERT INTO people VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", people_rows)
    if rel_rows:
        con.executemany("INSERT INTO relations VALUES (?,?,?,?,?)", rel_rows)
    if alias_rows:
        con.executemany("INSERT INTO aliases VALUES (?,?,?,?)", alias_rows)
    if tag_rows:
        con.executemany("INSERT INTO person_tags VALUES (?,?)", tag_rows)
    if attr_rows:
        con.executemany("INSERT INTO person_attributes VALUES (?,?,?,?)", attr_rows)
    if career_rows:
        con.executemany("INSERT INTO person_careers VALUES (?,?,?,?,?,?,?,?)", career_rows)
    if news_rows:
        con.executemany("INSERT INTO person_news VALUES (?,?,?,?,?,?,?,?)", news_rows)
    if ps_rows:
        con.executemany("INSERT INTO person_sources VALUES (?,?)", ps_rows)

    # 3. Maternal snapshot
    mat_rows = []
    for pid, v in maternal.items():
        dates = v.get("dates") or ""
        parts = dates.split("–")
        byr = _extract_year(parts[0]) if parts else None
        dyr = _extract_year(parts[1]) if len(parts) > 1 else None
        mname = v.get("name", "")
        mplace = v.get("place", "")
        mat_rows.append((
            pid,
            mname,
            _fold(mname),
            v.get("gen"),
            dates,
            byr,
            dyr,
            mplace,
            1 if pid in people_ids else 0,
        ))
        fts_rows.append(("maternal", pid, f"{pid} {mname}", f"{dates} {mplace}", f"Gen {v.get('gen', '?')}"))
    if mat_rows:
        con.executemany("INSERT INTO maternal_profiles VALUES (?,?,?,?,?,?,?,?,?)", mat_rows)

    # 4. Ancestry trees
    anc_rows = []
    for tname, tdata in anc_trees.items():
        plist = tdata.get("people", {})
        items = plist.values() if isinstance(plist, dict) else plist
        for ap in items:
            apid = str(ap.get("pid", ""))
            fname = ap.get("fullName") or ""
            ffold = _fold(fname)
            bdate = ap.get("birthDate") or ""
            bplace = ap.get("birthPlace") or ""
            ddate = ap.get("deathDate") or ""
            dplace = ap.get("deathPlace") or ""
            anc_rows.append((
                tname,
                apid,
                fname,
                ffold,
                ffold[-6:],
                ap.get("gen"),
                bdate,
                _extract_year(bdate),
                bplace,
                ddate,
                _extract_year(ddate),
                dplace,
            ))
            fts_rows.append((
                "ancestry",
                f"{tname}:{apid}",
                fname,
                f"{bdate} {bplace} {ddate} {dplace}",
                tname,
            ))
    if anc_rows:
        con.executemany("INSERT INTO ancestry_profiles VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", anc_rows)

    # 5. Local files (documents/ + ancestry/media/)
    lf_rows = []
    seen_paths: set[str] = set()
    for bucket_name in ("uploaded_media", "record_images"):
        for item in media_manifest.get(bucket_name, ()):
            lp = item.get("local_path") or ""
            if not lp or lp in seen_paths:
                continue
            seen_paths.add(lp)
            is_ref = 1 if lp in referenced_paths else 0
            folder = os.path.dirname(lp) or "."
            phint = item.get("person", "")
            phint_norm = phint.replace(".", "").lower() if phint else ""
            thint = item.get("title", "")
            lf_rows.append((lp, folder, "ancestry_media", item.get("tree", ""), phint, phint_norm, thint, is_ref))
            fts_rows.append(("local_file", lp, f"{phint} {thint}", lp, "ancestry_media"))

    doc_dir = ROOT / "documents"
    if doc_dir.exists():
        for rel, parent_rel, stem in _collect_doc_files(doc_dir, root_str):
            if rel in seen_paths:
                continue
            seen_paths.add(rel)
            is_ref = 1 if rel in referenced_paths else 0
            thint = stem.replace("_", " ")
            lf_rows.append((rel, parent_rel, "documents", "", "", "", thint, is_ref))
            fts_rows.append(("local_file", rel, thint, rel, "documents"))
    if lf_rows:
        con.executemany("INSERT INTO local_files VALUES (?,?,?,?,?,?,?,?)", lf_rows)

    # 6. Research ledger (batch executemany)
    ro_rows = []
    for idx, r in enumerate(ledger.get("ruled_out", ()), 1):
        kws = ", ".join(r.get("keywords", ()))
        rname = r.get("name", "")
        rbranch = r.get("branch", "")
        rreason = r.get("reason", "")
        ro_rows.append((idx, rname, rbranch, rreason, kws))
        fts_rows.append(("ruled_out", str(idx), rname, f"{rbranch} {rreason} {kws}", rbranch))
    if ro_rows:
        con.executemany("INSERT INTO ledger_ruled_out (id, name, branch, reason, keywords) VALUES (?,?,?,?,?)", ro_rows)

    na_rows = []
    na_idx = 0
    for n in ledger.get("negative_archives", ()):
        na_idx += 1
        narch = n.get("archive", "")
        nbranch = n.get("branch", "")
        ntarget = n.get("target", "")
        nstatus = n.get("status", "")
        ngap = n.get("gap_or_next", "")
        na_rows.append((na_idx, narch, nbranch, ntarget, nstatus, ngap))
        fts_rows.append(("negative_archive", str(na_idx), narch, f"{nbranch} {ntarget} {ngap}", nstatus))
    for e in ledger.get("exhausted_searches", ()):
        na_idx += 1
        narch = e.get("archive", "")
        nbranch = e.get("branch", "")
        ntarget = e.get("target", "")
        nstatus = e.get("status", "exhausted_negative")
        ngap = e.get("gap_or_next") or e.get("result") or ""
        na_rows.append((na_idx, narch, nbranch, ntarget, nstatus, ngap))
        fts_rows.append(("negative_archive", str(na_idx), narch, f"{nbranch} {ntarget} {ngap}", nstatus))
    if na_rows:
        con.executemany("INSERT INTO ledger_archives (id, archive, branch, target, status, gap_or_next) VALUES (?,?,?,?,?,?)", na_rows)

    cnc_rows = []
    for cpid, cinfo in (ledger.get("checked_news_careers") or {}).items():
        if not isinstance(cinfo, dict):
            continue
        checked = cinfo.get("checked", "")
        tier = cinfo.get("tier", "")
        status = cinfo.get("status", "")
        notes = cinfo.get("notes", "")
        cnc_rows.append((cpid, checked, tier, status, notes))
        fts_rows.append(("checked_news_careers", cpid, cpid, f"{tier} {status} {notes}", checked))
    if cnc_rows:
        con.executemany("INSERT INTO ledger_checked_news_careers VALUES (?,?,?,?,?)", cnc_rows)

    # 7. Markdown logs
    log_rows = []
    for fname in ("SEARCH_LOG.md", "OPEN_QUESTIONS.md", *_EXTRA_MD):
        p = ROOT / fname
        if not p.exists():
            continue
        cur_heading = ""
        for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                cur_heading = stripped.lstrip("# ").strip()
            log_rows.append((fname, idx, cur_heading, stripped))
            fts_rows.append(("log_line", f"{fname}:{idx}", cur_heading, stripped, fname))
    if log_rows:
        con.executemany("INSERT INTO log_lines (file, line_no, heading, text) VALUES (?,?,?,?)", log_rows)

    # 8. Populate FTS5 in one bulk batch (populate `folded` for non-decomposing ß/ł/đ/ø so ASCII queries match)
    if fts_rows:
        _non_decomp = re.compile(r"[łŁđĐøØßẞ]")
        fts_with_fold = [
            (et, eid, t, b, ex, fold(f"{t} {b}") if (_non_decomp.search(t or "") or _non_decomp.search(b or "")) else "")
            for et, eid, t, b, ex in fts_rows
        ]
        con.executemany(
            "INSERT INTO fts_all (entity_type, entity_id, title, body, extra, folded) VALUES (?,?,?,?,?,?)",
            fts_with_fold,
        )

    # 9. Build all secondary, covering, and partial indexes in one sequential pass after bulk load
    con.executescript(
        """
        CREATE INDEX idx_people_gen ON people(gen);
        CREATE INDEX idx_people_lineage ON people(lineage, is_direct);
        CREATE INDEX idx_people_years ON people(born_year, died_year);
        CREATE INDEX idx_people_country ON people(birth_country);
        CREATE INDEX idx_people_fold ON people(name_fold);
        CREATE INDEX idx_people_suffix6_byr ON people(name_suffix6, born_year);
        CREATE INDEX idx_people_direct_local ON people(is_direct, local_source_count, gen, name);
        CREATE INDEX idx_people_direct_gen_name ON people(is_direct DESC, gen ASC, name ASC);
        CREATE INDEX idx_people_prob ON people(is_direct, gen, name) WHERE probable_parents > 0;
        CREATE INDEX idx_people_walls ON people(is_direct, gen, name) WHERE parent_count = 0 AND child_count > 0 AND living = 0;

        CREATE INDEX idx_rel_type_src_dst ON relations(rel_type, src_id, dst_id);
        CREATE INDEX idx_rel_src ON relations(src_id, rel_type);
        CREATE INDEX idx_rel_dst ON relations(dst_id, rel_type, src_id);

        CREATE INDEX idx_alias_pid ON aliases(person_id);
        CREATE INDEX idx_alias_fold ON aliases(alias_fold);

        CREATE INDEX idx_ptag_pid ON person_tags(person_id);
        CREATE INDEX idx_ptag_tag ON person_tags(tag);

        CREATE INDEX idx_pattr_pid ON person_attributes(person_id);
        CREATE INDEX idx_pattr_key ON person_attributes(attr_key);

        CREATE INDEX idx_pcar_pid ON person_careers(person_id);
        CREATE INDEX idx_pnews_pid ON person_news(person_id);

        CREATE INDEX idx_sources_domain ON sources(domain);
        CREATE INDEX idx_sources_local ON sources(is_local, local_exists);
        CREATE INDEX idx_sources_url ON sources(url) WHERE url != '';
        CREATE INDEX idx_sources_ref ON sources(ref_count) WHERE ref_count = 0;

        CREATE INDEX idx_ps_pid ON person_sources(person_id);
        CREATE INDEX idx_ps_sid ON person_sources(source_id);

        CREATE INDEX idx_mat_fold ON maternal_profiles(name_fold);
        CREATE INDEX idx_anc_fold ON ancestry_profiles(name_fold);
        CREATE INDEX idx_anc_suffix6_byr ON ancestry_profiles(name_suffix6, birth_year);
        CREATE INDEX idx_anc_tree ON ancestry_profiles(tree);

        CREATE INDEX idx_lf_ref ON local_files(is_referenced, bucket);
        CREATE INDEX idx_lf_unref_hint ON local_files(person_hint_norm) WHERE is_referenced = 0 AND person_hint != '';

        CREATE INDEX idx_log_file ON log_lines(file);
        """
    )

    # 10. Pre-folded spelling variants + fingerprints
    sv_groups = [
        [_fold(x) for x in [canon] + list(alts)]
        for canon, alts in (ledger.get("spelling_variants") or {}).items()
    ]
    meta_rows = list(current_fingerprints().items())
    meta_rows.append(("__spelling_variants__", _dumps(sv_groups, ensure_ascii=False, separators=(",", ":"))))
    con.executemany("INSERT INTO meta VALUES (?,?)", meta_rows)

    con.execute("ANALYZE")
    con.commit()
    con.close()

    os.replace(tmp_path, db_path)
    out = _open_read_connection(db_path)
    return out, (time.perf_counter() - t0)


def ensure_index(force: bool = False) -> tuple[sqlite3.Connection, bool, float]:
    """Return an open read-ready SQLite connection, rebuilding only if stale."""
    t0 = time.perf_counter()
    if not force and DB_PATH.exists():
        con = _open_read_connection(DB_PATH)
        if not is_stale(con):
            return con, False, (time.perf_counter() - t0)
        con.close()
    con, elapsed = rebuild_index(DB_PATH)
    return con, True, elapsed


_CJK_TOK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")


def fts_query_for_terms(terms: list[str]) -> str:
    """Build a safe FTS5 OR query from folded search terms."""
    parts = []
    for t in terms:
        cleaned = _FTS_CLEAN_RE.sub(" ", t).strip()
        if not cleaned:
            continue
        tokens = cleaned.split()
        if len(tokens) == 1:
            tok = tokens[0]
            # Exact-token match for short 2-3 char Latin surnames (Wu/Ng/Li/Ho) to avoid noisy prefix hits
            parts.append(f'"{tok}"*' if (len(tok) >= 4 or _CJK_TOK_RE.search(tok)) else f'"{tok}"')
        else:
            phrase = " ".join(f'"{tok}"' for tok in tokens)
            parts.append(f"({phrase})")
    return " OR ".join(dict.fromkeys(parts)) if parts else '""'


if __name__ == "__main__":
    con, rebuilt, dt = ensure_index(force=True)
    counts = {
        tbl: con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        for tbl in ("people", "relations", "sources", "maternal_profiles", "ancestry_profiles", "local_files", "ledger_ruled_out", "ledger_archives", "log_lines", "fts_all")
    }
    print(f"Built {DB_PATH.name} in {dt*1000:.1f} ms ({DB_PATH.stat().st_size//1024} KB):")
    for k, v in counts.items():
        print(f"  {k}: {v}")
