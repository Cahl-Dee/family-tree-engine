#!/usr/bin/env python3
"""Scalable, offline-first place geocoder for family-tree-engine.

Resolution order (offline, deterministic):
  1. Exact normalized match in <data>/geocode_cache.json
  2. Keyword match in <data>/site_rules.json["geocoder"] (manual overrides)
  3. Built-in world Admin-1 + Country gazetteer (engine/gazetteer.json)
  4. Built-in major cities & historical regions (DEFAULT_GEO)
  5. Country-level fallback in engine/gazetteer.json

Online mode (--geocode / geocode_missing):
  Queries OpenStreetMap Nominatim (free, no API key, 1 req/s) for any place
  that is unmapped, fell back to a country centroid, or has a town-level name
  that only matched at region level, and saves results to <data>/geocode_cache.json.

Usage:
  python3 engine/geocoder.py --data . [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from heritage import match_historical
from privacy_rules import US_ST, is_living_privacy, living_place, load_site_and_rules

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "family-tree-engine/1.0 (+https://github.com/Cahl-Dee/family-tree-engine)"

# Major world cities and historical regions for fast zero-config fallback
DEFAULT_GEO: list[tuple[str, float, float]] = [
    ("Rome", 41.903, 12.496), ("Naples", 40.852, 14.268), ("Milan", 45.464, 9.19),
    ("Florence", 43.77, 11.256), ("Palermo", 38.116, 13.361), ("Sicily", 37.6, 14.0), ("Italy", 42.5, 12.8),
    ("Zurich", 47.377, 8.542), ("Geneva", 46.204, 6.143), ("Basel", 47.559, 7.588),
    ("Bern", 46.948, 7.447), ("Switzerland", 46.8, 8.2),
    ("Berlin", 52.52, 13.405), ("Munich", 48.135, 11.582), ("Munchen", 48.135, 11.582), ("Hamburg", 53.551, 9.994),
    ("Frankfurt", 50.111, 8.682), ("Cologne", 50.938, 6.96), ("Koln", 50.938, 6.96),
    ("Vienna", 48.208, 16.373), ("Bavaria", 48.9, 11.4), ("Prussia", 52.5, 13.4), ("Germany", 51.0, 10.0),
    ("Amsterdam", 52.368, 4.904), ("Netherlands", 52.1, 5.3),
    ("Paris", 48.857, 2.352), ("Lyon", 45.764, 4.836), ("France", 47.5, 3.0),
    ("London", 51.507, -0.128), ("Edinburgh", 55.953, -3.188), ("Dublin", 53.35, -6.26),
    ("Ireland", 53.4, -8.0), ("England", 52.0, -1.0), ("Scotland", 56.5, -4.2), ("Wales", 52.13, -3.78), ("United Kingdom", 54.0, -2.0),
    ("Madrid", 40.417, -3.704), ("Barcelona", 41.387, 2.169), ("Spain", 40.4, -3.7),
    ("Lisbon", 38.722, -9.139), ("Portugal", 39.5, -8.0),
    ("Warsaw", 52.23, 21.012), ("Krakow", 50.065, 19.945), ("Lodz", 51.759, 19.456), ("Gdansk", 54.352, 18.647),
    ("Wroclaw", 51.108, 17.039), ("Poznan", 52.406, 16.925), ("Bialystok", 53.132, 23.169),
    ("Vilna", 54.687, 25.28), ("Vilnius", 54.687, 25.28), ("Minsk", 53.901, 27.559),
    ("Lviv", 49.84, 24.03), ("Lwow", 49.84, 24.03), ("Galicia", 49.84, 24.03),
    ("Kyiv", 50.45, 30.523), ("Kiev", 50.45, 30.523), ("Odessa", 46.482, 30.723), ("Poland", 52.0, 19.0),
    ("Moscow", 55.756, 37.617), ("St. Petersburg", 59.934, 30.335), ("Saint Petersburg", 59.934, 30.335),
    ("Leningrad", 59.934, 30.335), ("Petrograd", 59.934, 30.335), ("Stalingrad", 48.708, 44.513),
    ("Volgograd", 48.708, 44.513), ("Sverdlovsk", 56.839, 60.606), ("Yekaterinburg", 56.839, 60.606),
    ("Stockholm", 59.329, 18.069), ("Goteborg", 57.709, 11.975), ("Gothenburg", 57.709, 11.975),
    ("Malmo", 55.605, 13.004), ("Oslo", 59.914, 10.752), ("Bergen", 60.391, 5.322), ("Trondheim", 63.431, 10.395),
    ("Copenhagen", 55.676, 12.568), ("Kobenhavn", 55.676, 12.568), ("Aarhus", 56.163, 10.204), ("Arhus", 56.163, 10.204),
    ("Helsinki", 60.17, 24.938), ("Reykjavik", 64.147, -21.943),
    ("Athens", 37.984, 23.728), ("Thessaloniki", 40.64, 22.944), ("Belgrade", 44.787, 20.449),
    ("Zagreb", 45.815, 15.982), ("Bucharest", 44.427, 26.103), ("Sofia", 42.698, 23.322),
    ("Beirut", 33.894, 35.502), ("بيروت", 33.894, 35.502), ("Aleppo", 36.202, 37.134), ("حلب", 36.202, 37.134), ("Damascus", 33.514, 36.277), ("دمشق", 33.514, 36.277),
    ("Jerusalem", 31.768, 35.214), ("القدس", 31.768, 35.214), ("Cairo", 30.044, 31.236), ("القاهرة", 30.044, 31.236), ("Alexandria", 31.20, 29.919),
    ("Tehran", 35.689, 51.389), ("تهران", 35.689, 51.389), ("Istanbul", 41.008, 28.978), ("Constantinople", 41.008, 28.978),
    ("Izmir", 38.424, 27.143), ("Smyrna", 38.424, 27.143), ("Baghdad", 33.315, 44.366), ("بغداد", 33.315, 44.366), ("Casablanca", 33.573, -7.589),
    ("Quito", -0.181, -78.468), ("Guatemala City", 14.635, -90.507), ("Ciudad de Guatemala", 14.635, -90.507),
    ("San Juan", 18.466, -66.106),
    ("Hong Kong", 22.319, 114.169), ("Macau", 22.199, 113.544), ("Singapore", 1.352, 103.82),
    ("Guangzhou", 23.129, 113.264), ("Canton", 23.129, 113.264),
    ("Москва", 55.756, 37.617), ("Санкт-Петербург", 59.934, 30.335), ("Екатеринбург", 56.839, 60.606),
    ("Київ", 50.45, 30.523), ("Львів", 49.84, 24.03), ("Харків", 49.993, 36.23), ("Одеса", 46.482, 30.723),
    ("Мінськ", 53.901, 27.559), ("Минск", 53.901, 27.559),
    ("北京", 39.904, 116.407), ("上海", 31.23, 121.474), ("台山", 22.252, 112.794), ("廈門", 24.48, 118.089),
    ("厦门", 24.48, 118.089), ("广东", 23.13, 113.264), ("廣東", 23.13, 113.264), ("福建", 26.074, 119.296),
    ("台北", 25.033, 121.565), ("臺北", 25.033, 121.565), ("新竹", 24.814, 120.968), ("香港", 22.319, 114.169),
    ("Edo", 35.676, 139.65), ("東京", 35.676, 139.65), ("大阪", 34.694, 135.502), ("京都", 35.012, 135.768),
    ("広島", 34.385, 132.455), ("沖縄", 26.212, 127.681), ("北海道", 43.064, 141.347),
    ("मुंबई", 19.076, 72.878), ("दिल्ली", 28.614, 77.209), ("कोलकाता", 22.573, 88.364),
    ("কলকাতা", 22.573, 88.364), ("لاہور", 31.52, 74.359), ("ঢাকা", 23.81, 90.413),
    ("சென்னை", 13.083, 80.271), ("தமிழ்நாடு", 11.127, 78.657),
    ("Batavia", -6.175, 106.827), ("Bangkok", 13.756, 100.502), ("กรุงเทพมหานคร", 13.756, 100.502),
    ("Salonika", 40.64, 22.944), ("Kishinev", 47.01, 28.864), ("Czernowitz", 48.292, 25.935),
    ("תל אביב", 32.085, 34.782), ("ירושלים", 31.768, 35.214), ("חיפה", 32.794, 34.99),
    ("Tiflis", 41.715, 44.827), ("Batumi", 41.617, 41.637), ("Kutaisi", 42.268, 42.695),
    ("Երևան", 40.187, 44.515), ("თბილისი", 41.715, 44.827), ("Алматы", 43.222, 76.851),
    ("Ташкент", 41.299, 69.24), ("Toshkent", 41.299, 69.24), ("Bakı", 40.409, 49.867),
    ("Тбилиси", 41.715, 44.827), ("Ереван", 40.187, 44.515), ("Баку", 40.409, 49.867),
    ("Cape Town", -33.925, 18.424), ("Kaapstad", -33.925, 18.424), ("Pretoria", -25.748, 28.229),
    ("Asmara", 15.323, 38.925), ("Mogadishu", 2.047, 45.318), ("አዲስ አበባ", 9.032, 38.747),
    ("Honolulu", 21.307, -157.858), ("Tahlequah", 35.915, -94.97),
    ("Caracas", 10.488, -66.879), ("Venezuela", 7.5, -66.0),
    ("Mexico City", 19.433, -99.133), ("Mexico", 23.6, -102.5),
    ("Toronto", 43.653, -79.383), ("Montreal", 45.502, -73.567), ("Canada", 56.1, -106.3),
    ("Brooklyn", 40.678, -73.944), ("Manhattan", 40.783, -73.971),
    ("Queens", 40.728, -73.795), ("Bronx", 40.845, -73.865),
    ("New York", 40.713, -74.006), ("Boston", 42.36, -71.059), ("Chicago", 41.878, -87.63),
    ("Philadelphia", 39.953, -75.165), ("San Francisco", 37.775, -122.419),
    ("Los Angeles", 34.052, -118.244), ("Seattle", 47.606, -122.332), ("Austin", 30.267, -97.743),
    ("California", 36.7, -119.4), ("Texas", 31.0, -100.0), ("Florida", 27.9, -81.5),
    ("Illinois", 40.0, -89.0), ("New Jersey", 40.1, -74.5), ("Massachusetts", 42.3, -71.8),
    ("Pennsylvania", 41.2, -77.2), ("Ohio", 40.4, -82.9), ("Virginia", 37.4, -78.7),
    ("Connecticut", 41.6, -72.7), ("Maryland", 39.0, -76.6), ("United States", 39.8, -98.6),
]

# New York City and its boroughs share a segment list with New York State ("Brooklyn, New York").
# The state centroid is far upstate, so these must win over the region match.
_NYC: dict[str, tuple[str, float, float]] = {
    "new york city": ("New York City", 40.713, -74.006),
    "brooklyn": ("Brooklyn", 40.678, -73.944),
    "manhattan": ("Manhattan", 40.783, -73.971),
    "queens": ("Queens", 40.728, -73.795),
    "bronx": ("Bronx", 40.845, -73.865),
    "the bronx": ("Bronx", 40.845, -73.865),
    "staten island": ("Staten Island", 40.579, -74.15),
}

_REGION_PREFIX_RE = re.compile(
    r"^(?:state of |estado(?: de)? |provincia(?: de)? |canton(?: of| de)? |region(?: of| de)? |dept\.?(?: of| de)? |departamento(?: de)? |municipio |edo\.?\s+)",
    re.I,
)
_REGION_SUFFIX_RE = re.compile(
    r"(?:\s+(?:oblast|krai|kray|guberniya|governorate|republic|ssr|область|край|губерния|губернія)|-(?:do|ken|fu|to))$",
    re.I,
)
_PAREN_RE = re.compile(r"\s*\(([^)]+)\)")
_UNKNOWN_PLACES = frozenset({"unknown", "?", "n/a", "none", "unspecified"})
_LOCALITY_ADDRESSTYPES = frozenset({
    "city", "town", "village", "hamlet", "suburb", "neighbourhood", "neighborhood",
    "quarter", "borough", "municipality", "locality", "isolated_dwelling", "city_district",
})


_NORM_EXTRA = str.maketrans({
    "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ð": "d", "Ð": "d",
    "ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "þ": "th", "Þ": "th", "ı": "i",
    "أ": "ا", "إ": "ا", "آ": "ا", "ی": "ي", "ک": "ك",
    "\u02bb": "", "\u02bc": "",
})


def _is_strip_mark(c: str) -> bool:
    o = ord(c)
    return (0x0300 <= o <= 0x036F) or (0x0591 <= o <= 0x05C7) or (0x064B <= o <= 0x065F) or o == 0x0670


def norm_key(s: str) -> str:
    """Lowercase, fold ß/ł/đ/ø, strip Latin diacritics & Arabic harakat, collapse whitespace."""
    s = (s or "").strip().casefold().translate(_NORM_EXTRA)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not _is_strip_mark(ch))
    s = unicodedata.normalize("NFC", s)
    return " ".join(s.split())


def clean_place_key(s: str) -> str:
    """Whitespace-normalized key preserving case/accents for geocode_cache.json."""
    return " ".join((s or "").strip().split())


def split_place(s: str) -> list[str]:
    return [p.strip() for p in re.split(r"[,،、，]", s or "") if p.strip()]


_GAZETTEER_SINGLETON = None


def _load_gazetteer() -> dict:
    global _GAZETTEER_SINGLETON
    if _GAZETTEER_SINGLETON is not None:
        return _GAZETTEER_SINGLETON
    gz_path = ENGINE_ROOT / "gazetteer.json"
    if not gz_path.exists():
        _GAZETTEER_SINGLETON = {"countries": {}, "country_aliases": {}, "admin1": {}}
        return _GAZETTEER_SINGLETON
    raw = json.loads(gz_path.read_text(encoding="utf-8"))
    countries_norm: dict[str, tuple[str, list[float]]] = {}
    for name, ll in raw.get("countries", {}).items():
        countries_norm[norm_key(name)] = (name, ll)
    for alias, target in raw.get("country_aliases", {}).items():
        t_entry = countries_norm.get(norm_key(target))
        if t_entry:
            countries_norm[norm_key(alias)] = t_entry

    admin1_by_country: dict[str, dict[str, tuple[str, list[float]]]] = {}
    all_admin1_names: set[str] = set()
    for c_name, regions in raw.get("admin1", {}).items():
        c_key = norm_key(c_name)
        bucket: dict[str, tuple[str, list[float]]] = {}
        lats: list[float] = []
        lons: list[float] = []
        for r_name, ll in regions.items():
            rk = norm_key(r_name)
            bucket[rk] = (r_name, ll)
            all_admin1_names.add(rk)
            if isinstance(ll, list) and len(ll) == 2:
                lats.append(float(ll[0]))
                lons.append(float(ll[1]))
        admin1_by_country[c_key] = bucket
        # Auto-synthesize country centroid for island/microstate countries present in admin1
        # but omitted from countries (e.g. Barbados, Singapore, Grenada, Saint Lucia).
        if c_key not in countries_norm and lats:
            countries_norm[c_key] = (c_name, [round(sum(lats) / len(lats), 3), round(sum(lons) / len(lons), 3)])

    # Re-resolve any country_aliases targeting newly synthesized countries
    for alias, target in raw.get("country_aliases", {}).items():
        ak = norm_key(alias)
        if ak not in countries_norm:
            t_entry = countries_norm.get(norm_key(target))
            if t_entry:
                countries_norm[ak] = t_entry

    _GAZETTEER_SINGLETON = {
        "countries": countries_norm,
        "admin1": admin1_by_country,
        "all_admin1_names": all_admin1_names,
    }
    return _GAZETTEER_SINGLETON


class Geocoder:
    """Multi-layer place geocoder with persistent JSON cache and Nominatim support."""

    def __init__(self, data_dir: pathlib.Path | str | None = None, rules: dict | None = None):
        self.data_dir = pathlib.Path(data_dir).resolve() if data_dir else None
        self.rules = rules or {}
        self.gz = _load_gazetteer()
        self.cache_path = (self.data_dir / "geocode_cache.json") if self.data_dir else None
        self.cache_raw: dict[str, dict] = {}
        self.cache_index: dict[str, dict] = {}
        if self.cache_path and self.cache_path.exists():
            try:
                loaded = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.cache_raw = loaded
                    for k, v in loaded.items():
                        if isinstance(v, dict):
                            self.cache_index[norm_key(k)] = v
            except (OSError, json.JSONDecodeError):
                pass

        self._rules_items = [
            [norm_key(k), None, [float(a), float(o)], k, self._classify_keyword(k)]
            for k, a, o in self.rules.get("geocoder", [])
        ]
        self._default_items = [
            [norm_key(k), None, [float(a), float(o)], k, self._classify_keyword(k)]
            for k, a, o in DEFAULT_GEO
        ]
        self._memo: dict[str, tuple[list[float] | None, str | None, str | None, str | None]] = {}

    _CITY_STATES = frozenset({"hong kong", "macau", "macao", "singapore"})

    def _classify_keyword(self, k: str) -> str:
        nk = norm_key(k)
        if nk in self._CITY_STATES:
            return "locality"
        if nk in self.gz["countries"]:
            return "country"
        if nk in self.gz.get("all_admin1_names", ()):
            return "region"
        return "locality"

    _CJK_SUB_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")

    def _match_keyword_list(self, s: str, s_norm: str, items: list) -> tuple[list[float], str, str] | None:
        for item in items:
            if item[0] in s_norm:
                if self._CJK_SUB_RE.search(item[0]):
                    return item[2], item[3], item[4]
                rx = item[1]
                if rx is None:
                    rx = re.compile(r"(?<!\w)" + re.escape(item[0]) + r"(?!\w)")
                    item[1] = rx
                if rx.search(s_norm):
                    return item[2], item[3], item[4]
        return None

    _UK_NATIONS = frozenset({"england", "scotland", "wales", "northern ireland"})

    _CAUCASUS_GE = frozenset({
        "tbilisi", "batumi", "kutaisi", "rustavi", "gori", "sukhumi", "zugdidi", "telavi", "poti",
        "adjara", "imereti", "kakheti", "abkhazia", "samegrelo", "guria", "kartli", "caucasus", "tiflis",
    })

    def _identify_country(self, parts: list[str]) -> tuple[str | None, list[float] | None, int]:
        """Return (canonical_country, ll, part_index) if a country is found in parts."""
        countries = self.gz["countries"]
        for idx in range(len(parts) - 1, -1, -1):
            nk = norm_key(parts[idx])
            hit = countries.get(nk)
            if hit:
                # Disambiguate "Atlanta, Georgia" (US state) vs "Tbilisi/Batumi, Georgia" (Caucasus country)
                if nk == "georgia" and len(parts) >= 2 and idx == len(parts) - 1:
                    geo_admin = self.gz["admin1"].get("georgia") or {}
                    if not any(norm_key(p) in geo_admin or norm_key(p) in self._CAUCASUS_GE for p in parts[:idx]):
                        continue
                return hit[0], hit[1], idx
            if nk in self._UK_NATIONS:
                uk = countries.get("united kingdom")
                if uk:
                    return uk[0], uk[1], idx
        # Also detect US state postal code / full state name as last segment (e.g. "Brooklyn, NY", "Hilo, Hawaiʻi")
        if parts:
            last_p = parts[-1]
            if last_p in US_ST or norm_key(last_p) in {norm_key(k) for k in US_ST}:
                hit = countries.get("united states")
                if hit:
                    return hit[0], hit[1], -1
        return None, None, -1

    def _match_gazetteer_region(self, parts: list[str], country_name: str | None, country_idx: int) -> tuple[list[float], str] | None:
        if not country_name:
            return None
        c_bucket = self.gz["admin1"].get(norm_key(country_name))
        if not c_bucket:
            return None
        # For US places, scan right-to-left so town names sharing a state name (e.g. "Kansas, Illinois"
        # or "Washington, Daviess County, Indiana") match the actual state rather than the town.
        # For non-US places, scan left-to-right so sub-regions (e.g. Isla de Margarita) beat broader states.
        search_parts = parts[:country_idx] if country_idx >= 0 else parts
        iter_parts = reversed(search_parts) if country_name == "United States" else search_parts
        for raw_part in iter_parts:
            candidates = [raw_part]
            stripped = _REGION_PREFIX_RE.sub("", raw_part).strip()
            if stripped and stripped != raw_part:
                candidates.append(stripped)
            suf_stripped = _REGION_SUFFIX_RE.sub("", stripped or raw_part).strip()
            if suf_stripped and suf_stripped not in candidates:
                candidates.append(suf_stripped)
            if country_name == "United States" and raw_part in US_ST:
                candidates.append(US_ST[raw_part])
            for cand in candidates:
                hit = c_bucket.get(norm_key(cand))
                if hit:
                    return hit[1], hit[0]
        # Historical unified Korea ("Korea", "Joseon") also covers North Korean provinces
        if country_name == "South Korea" and country_idx >= 0 and norm_key(parts[country_idx]) in ("korea", "joseon"):
            nk_bucket = self.gz["admin1"].get("north korea") or {}
            for raw_part in search_parts:
                suf = _REGION_SUFFIX_RE.sub("", raw_part).strip()
                for cand in (raw_part, suf):
                    hit = nk_bucket.get(norm_key(cand))
                    if hit:
                        return hit[1], hit[0]
        # Historical British India also covers Pakistan and Bangladesh regions (e.g. Lahore/Karachi/Dacca)
        if country_name == "India" and country_idx >= 0 and norm_key(parts[country_idx]) == "british india":
            for sub_c in ("pakistan", "bangladesh"):
                sb = self.gz["admin1"].get(sub_c) or {}
                for raw_part in search_parts:
                    hit = sb.get(norm_key(raw_part))
                    if hit:
                        return hit[1], hit[0]
        # Constituent UK nation fallback (e.g. "Northern Ireland", "Wales", "Scotland")
        if country_name == "United Kingdom" and country_idx >= 0:
            nk = norm_key(parts[country_idx])
            if nk in self._UK_NATIONS:
                hit = c_bucket.get(nk)
                if hit:
                    return hit[1], hit[0]
        return None

    @staticmethod
    def _match_nyc(parts: list[str]) -> tuple[str, float, float] | None:
        keys = [norm_key(p) for p in parts]
        for k in keys:
            if k in _NYC:
                return _NYC[k]
        # "New York, New York[, United States]" names the city, then the state
        if keys.count("new york") + keys.count("ny") >= 2:
            return _NYC["new york city"]
        return None

    def resolve(self, s: str) -> tuple[list[float] | None, str | None, str | None, str | None]:
        """Resolve a place string to (ll, label, level, source).

        level is one of: 'locality', 'region', 'country', or None.
        source is one of: 'cache', 'rules', 'gazetteer', 'default', or None.
        """
        if not s or not isinstance(s, str):
            return None, None, None, None
        s_clean = clean_place_key(s)
        if not s_clean or s_clean.lower() in _UNKNOWN_PLACES:
            return None, None, None, None
        cached_res = self._memo.get(s_clean)
        if cached_res is not None:
            return cached_res

        s_norm = norm_key(s_clean)

        # 1. Persistent full-string geocode cache
        ce = self.cache_index.get(s_norm)
        if ce and not ce.get("unresolved") and ce.get("lat") is not None and ce.get("lon") is not None:
            res = ([float(ce["lat"]), float(ce["lon"])], ce.get("label") or split_place(s_clean)[0], ce.get("level") or "locality", "cache")
            self._memo[s_clean] = res
            return res

        # 2. Manual overrides in site_rules.json["geocoder"]
        hit = self._match_keyword_list(s_clean, s_norm, self._rules_items)
        if hit:
            res = (hit[0], hit[1], hit[2], "rules")
            self._memo[s_clean] = res
            return res

        # 2b. Historical South Asian city names ("Lyallpur, Punjab, British India")
        old = match_historical(s_clean, self.rules.get("historical_places"))
        if old:
            res = ([float(old[3]), float(old[4])], str(old[1]).split(",")[0], "locality", "default")
            self._memo[s_clean] = res
            return res

        # 3. Built-in world Admin-1 gazetteer (country-scoped, zero name collisions)
        parts = split_place(s_clean)
        c_name, c_ll, c_idx = self._identify_country(parts)
        reg_hit = self._match_gazetteer_region(parts, c_name, c_idx)
        if reg_hit:
            city = self._match_nyc(parts) if reg_hit[1] == "New York" else None
            if city:
                res = ([city[1], city[2]], city[0], "locality", "default")
                self._memo[s_clean] = res
                return res
            # Prefer a specific locality in DEFAULT_GEO (e.g. "Montreal" in "Montréal, Québec, Canada")
            # over a huge province/state centroid when the first segment names that city.
            if len(parts) >= 2:
                first_norm = norm_key(parts[0])
                for item in self._default_items:
                    if item[4] == "locality" and item[0] == first_norm:
                        res = (item[2], item[3], "locality", "default")
                        self._memo[s_clean] = res
                        return res
            res = (reg_hit[0], reg_hit[1], "region", "gazetteer")
            self._memo[s_clean] = res
            return res

        # 4. Built-in major cities & historical regions
        # When Step 3 already identified an authoritative country (e.g. Nouvelle-France -> Canada),
        # skip country-level DEFAULT_GEO entries so "France" doesn't hijack "Montréal, Nouvelle-France".
        default_items = [it for it in self._default_items if it[4] != "country"] if c_name else self._default_items
        hit = self._match_keyword_list(s_clean, s_norm, default_items)
        if hit:
            res = (hit[0], hit[1], hit[2], "default")
            self._memo[s_clean] = res
            return res

        # 5. Built-in country fallback
        if c_name and c_ll:
            res = (c_ll, c_name, "country", "gazetteer")
            self._memo[s_clean] = res
            return res

        self._memo[s_clean] = (None, None, None, None)
        return None, None, None, None

    def geo(self, s: str) -> tuple[list[float] | None, str | None]:
        """Backwards-compatible (ll, label) lookup."""
        ll, pl, _, _ = self.resolve(s)
        return ll, pl

    def needs_geocoding(self, s: str) -> bool:
        """Return True if a place string would benefit from online Nominatim lookup."""
        s_clean = clean_place_key(s)
        if not s_clean or s_clean.lower() in _UNKNOWN_PLACES:
            return False
        if norm_key(s_clean) in self.cache_index:
            return False
        ll, pl, level, _ = self.resolve(s_clean)
        parts = split_place(s_clean)
        if ll is None:
            return True
        # Specific place fell back to country centroid
        if len(parts) >= 2 and level == "country":
            return True
        # 2-part UK place fell back to constituent nation centroid ("Bath, England")
        if len(parts) >= 2 and level == "region" and norm_key(pl or "") in self._UK_NATIONS:
            return True
        # Town-level place (3+ segments) only matched a broad region/state
        if len(parts) >= 3 and level == "region":
            return True
        return False

    @staticmethod
    def _candidate_queries(place: str) -> list[tuple[str, str]]:
        """Generate (query, label) candidates from most specific to broader, never bare country."""
        parts = split_place(place)
        if not parts:
            return []
        out: list[tuple[str, str]] = []
        seen: set[str] = set()

        def add(q: str, lbl: str):
            qk = norm_key(q)
            if qk and qk not in seen:
                seen.add(qk)
                out.append((q, lbl.strip()))

        # Handle parentheticals in the leftmost segment, e.g. "Los Hatos (Altagracia), ..."
        first = parts[0]
        rest = parts[1:]
        m = _PAREN_RE.search(first)
        if m:
            outer = _PAREN_RE.sub("", first).strip()
            inner = m.group(1).strip()
            if outer and inner:
                add(", ".join([outer, inner] + rest), outer)
                add(", ".join([inner] + rest), inner)
                add(", ".join([outer] + rest), outer)
        add(", ".join(parts), _PAREN_RE.sub("", first).strip() or first)

        # Peel leftmost segments while at least 2 segments remain (avoid bare country)
        for i in range(1, max(1, len(parts) - 1)):
            sub = parts[i:]
            if len(sub) >= 2:
                lbl = _PAREN_RE.sub("", sub[0]).strip() or sub[0]
                add(", ".join(sub), lbl)
        return out

    @staticmethod
    def _query_nominatim(query: str, timeout: float = 10.0) -> dict | None:
        url = f"{NOMINATIM_URL}?{urllib.parse.urlencode({'q': query, 'format': 'jsonv2', 'limit': '1'})}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
            return None
        if isinstance(data, list) and data:
            return data[0]
        return None

    def geocode_missing(
        self,
        places: list[str] | set[str],
        *,
        dry_run: bool = False,
        rate_limit_s: float = 1.05,
        fetcher=None,
        verbose: bool = True,
    ) -> dict[str, dict]:
        """Resolve all uncached/coarse places via Nominatim and persist to geocode_cache.json."""
        query_fn = fetcher or self._query_nominatim
        todo = sorted({clean_place_key(p) for p in places if p and self.needs_geocoding(p)})
        if not todo:
            if verbose:
                print("Geocoder: all places already resolved.")
            return {}

        added: dict[str, dict] = {}
        last_call = 0.0
        for place in todo:
            hit_entry = None
            for q, lbl in self._candidate_queries(place):
                if fetcher is None and last_call > 0:
                    wait = rate_limit_s - (time.monotonic() - last_call)
                    if wait > 0:
                        time.sleep(wait)
                last_call = time.monotonic()
                res = query_fn(q)
                if res and "lat" in res and "lon" in res:
                    atype = str(res.get("addresstype") or res.get("type") or "").lower()
                    level = "locality" if (atype in _LOCALITY_ADDRESSTYPES or len(split_place(q)) >= 3) else "region"
                    hit_entry = {
                        "lat": round(float(res["lat"]), 4),
                        "lon": round(float(res["lon"]), 4),
                        "label": lbl,
                        "level": level,
                    }
                    break
            if hit_entry is None:
                hit_entry = {"unresolved": True}
            added[place] = hit_entry
            if verbose:
                if hit_entry.get("unresolved"):
                    print(f"  [unresolved] {place}")
                else:
                    print(f"  [geocoded]   {place} -> {hit_entry['label']} ({hit_entry['lat']}, {hit_entry['lon']})")
            if not dry_run:
                self.cache_raw[place] = hit_entry
                self.cache_index[norm_key(place)] = hit_entry
                self._memo.pop(place, None)

        if not dry_run and added and self.cache_path:
            ordered = dict(sorted(self.cache_raw.items(), key=lambda kv: norm_key(kv[0])))
            self.cache_path.write_text(
                json.dumps(ordered, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            if verbose:
                print(f"Saved {len(added)} entries to {self.cache_path}")
        return added


def collect_effective_birthplaces(data_dir: pathlib.Path, rules: dict) -> list[tuple[str, str]]:
    """Return [(person_id, effective_birthplace)] for all non-under13 people in people.json."""
    people = json.loads((data_dir / "people.json").read_text(encoding="utf-8"))
    out: list[tuple[str, str]] = []
    for p in people:
        if p.get("under13"):
            continue
        bp = (p.get("birthplace") or "").strip()
        if not bp:
            continue
        eff = living_place(bp, rules) if is_living_privacy(p, rules) else bp
        if eff:
            out.append((p["id"], eff))
    return out


def audit_birthplaces(data_dir: pathlib.Path, rules: dict, geocoder: Geocoder | None = None) -> list[str]:
    """Return integrity error messages for unmapped or country-fallback birthplaces in people.json."""
    gc = geocoder or Geocoder(data_dir, rules)
    issues: list[str] = []
    seen_places: dict[str, list[str]] = {}
    for pid, eff in collect_effective_birthplaces(data_dir, rules):
        if clean_place_key(eff).lower() in _UNKNOWN_PLACES:
            continue
        ll, pl, level, _ = gc.resolve(eff)
        if ll is None:
            seen_places.setdefault(f"unmapped|{eff}", []).append(pid)
        elif "," in eff and level == "country":
            seen_places.setdefault(f"country|{eff}|{pl}", []).append(pid)

    for key, pids in sorted(seen_places.items()):
        parts = key.split("|")
        sample = ", ".join(pids[:3]) + (f" (+{len(pids)-3} more)" if len(pids) > 3 else "")
        if parts[0] == "unmapped":
            issues.append(
                f"Geocoding gap: birthplace {parts[1]!r} ({sample}) could not be mapped "
                "(run `python3 explorer.py --geocode` or add to site_rules.json)"
            )
        else:
            issues.append(
                f"Geocoding gap: birthplace {parts[1]!r} ({sample}) fell back to country {parts[2]!r} "
                "(run `python3 explorer.py --geocode` or add to site_rules.json)"
            )
    return issues


def main():
    ap = argparse.ArgumentParser(description="Auto-geocode uncached birthplaces into geocode_cache.json.")
    ap.add_argument("--data", default=".", help="Directory containing people.json")
    ap.add_argument("--dry-run", action="store_true", help="Print what would be geocoded without writing cache")
    args = ap.parse_args()
    data_dir = pathlib.Path(args.data).resolve()
    _, rules = load_site_and_rules(data_dir)
    gc = Geocoder(data_dir, rules)
    places = [eff for _, eff in collect_effective_birthplaces(data_dir, rules)]
    gc.geocode_missing(places, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
