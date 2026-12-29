#!/usr/bin/env python3
"""Smart migration gap detection, inference, and validation for family-tree-engine.

Zero external dependencies — uses geocoder.py, gazetteer.json, and privacy_rules.py.

Schema for person["migrations"] entries (100% backward-compatible):
  {
    "date": "c. 1885–1889",          # optional; year-only for living people
    "from": "Origin Place",          # at least one of 'from' or 'to' required
    "to": "Destination Place",
    "status": "confirmed"|"probable"|"inferred",  # optional; omitted -> "confirmed"
    "basis": "Human-readable reason",             # optional; recommended for inferred/probable
    "sources": ["src_id", ...]                    # optional; list of non-private sources.json IDs
  }
"""
from __future__ import annotations

import json
import math
import pathlib
import re
from typing import Any

from geocoder import Geocoder, clean_place_key, norm_key, split_place
from privacy_rules import (
    MONTH_RE,
    US_ST,
    check_living_pii_text,
    extract_year,
    fold,
    is_child_person,
    is_living_privacy,
    is_private_site_source,
    living_place,
    load_site_and_rules,
    validate_living_career_place,
)

MIGRATION_STATUSES = ("confirmed", "probable", "inferred")
_VALID_MIGRATION_STATUSES = frozenset(MIGRATION_STATUSES)
_STATUS_RANK = {"inferred": 0, "probable": 1, "confirmed": 2}

DEFAULT_THRESHOLD_KM = 35.0

_UNKNOWN_PLACES = frozenset({
    "", "unknown", "?", "n/a", "none", "unspecified", "unk", "unk.",
})
_QUALIFIER_PREFIX_RE = re.compile(
    r"^(?:near|probably|prob\.?|possibly|poss\.?|circa|c\.|about|abt\.?|at|in|of|from)\s+",
    re.I,
)
_ADMIN_SUFFIX_RE = re.compile(
    r"\s+(?:county|co\.?|parish|township|twp\.?|borough|boro\.?|municipality|municipio|district|dist\.?|canton|province|provincia|state|estado|dept\.?|departamento|region|commune|comune|frazione)$",
    re.I,
)
_ADMIN_PREFIX_RE = re.compile(
    r"^(?:county of |parish of |township of |borough of |city of |town of |village of |state of |estado(?: de)? |provincia(?: de)? |canton(?: of| de)? |region(?: of| de)? |dept\.?(?: of| de)? |departamento(?: de)? |municipio(?: de)? |comune di |edo\.?\s+)",
    re.I,
)
_PAREN_RE = re.compile(r"\s*\([^)]*\)")
_CEMETERY_HINT_RE = re.compile(
    r"\b(?:cemetery|cem\.?|memorial\s+park|memorial\s+gardens|graveyard|burial\s+ground|churchyard|mausoleum|abbey|crematorium|cementerio|cimitero|friedhof)\b",
    re.I,
)
_PLOT_HINT_RE = re.compile(
    r"\b(?:section|sec\.?|grave|lot|plot|row|tier|block|crypt|niche|vault|range|div(?:ision)?)\s*[#:\-]?\s*\d",
    re.I,
)
_NON_RESIDENTIAL_PLACE_RE = re.compile(
    r"\b(?:theater|theatre|merchant\s+marine|atlantic|pacific|caribbean|overseas|aboard|uss\s|s\.s\.\s|wwii|wwi|world\s+war|front|battle|campaign|lagoon|atoll|sea|ocean|fleet|squadron)\b",
    re.I,
)
_COMPOUND_PLACE_RE = re.compile(r"\s+(?:&|and)\s+|;", re.I)
_MIL_CAREER_RE = re.compile(
    r"\b(?:u\.s\.\s*(?:army|navy|marine\s+corps|air\s+force|coast\s+guard|military)|"
    r"united\s+states\s*(?:army|navy|marine\s+corps|air\s+force)|"
    r"merchant\s+marine|army\s+air\s+forces|army\s+transport|prussian\s+army|"
    r"infantryman|soldier|soldato|tank\s+crewman|private\s+first\s+class|"
    r"staff\s+sergeant|military\s+draftee|wwii|wwi|veteran)\b",
    re.I,
)
# Canonicalize sub-regions/provinces that coexist with parent Admin-1 regions in gazetteer.json
_ADMIN1_CANON: dict[tuple[str, str], str] = {
    ("italy", "agrigento"): "Sicily",
    ("italy", "caltanissetta"): "Sicily",
    ("italy", "catania"): "Sicily",
    ("italy", "enna"): "Sicily",
    ("italy", "messina"): "Sicily",
    ("italy", "palermo"): "Sicily",
    ("italy", "ragusa"): "Sicily",
    ("italy", "siracusa"): "Sicily",
    ("italy", "syracuse"): "Sicily",
    ("italy", "trapani"): "Sicily",
    ("italy", "avellino"): "Campania",
    ("italy", "benevento"): "Campania",
    ("italy", "caserta"): "Campania",
    ("italy", "naples"): "Campania",
    ("italy", "napoli"): "Campania",
    ("italy", "salerno"): "Campania",
    ("italy", "campobasso"): "Molise",
    ("italy", "isernia"): "Molise",
    ("italy", "frosinone"): "Lazio",
    ("italy", "latina"): "Lazio",
    ("italy", "rieti"): "Lazio",
    ("italy", "roma"): "Lazio",
    ("italy", "rome"): "Lazio",
    ("italy", "viterbo"): "Lazio",
    ("venezuela", "isla de margarita"): "Nueva Esparta",
    ("venezuela", "margarita"): "Nueva Esparta",
    ("venezuela", "distrito federal"): "Distrito Capital",
}


def haversine_km(ll1: list[float] | tuple[float, float], ll2: list[float] | tuple[float, float]) -> float:
    """Great-circle distance in kilometers between two [lat, lon] pairs."""
    lat1, lon1 = math.radians(float(ll1[0])), math.radians(float(ll1[1]))
    lat2, lon2 = math.radians(float(ll2[0])), math.radians(float(ll2[1]))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2.0) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2.0) ** 2
    return 6371.0088 * 2.0 * math.asin(min(1.0, math.sqrt(a)))


def _clean_segment(seg: str) -> str:
    s = _PAREN_RE.sub("", seg or "").strip()
    s = _QUALIFIER_PREFIX_RE.sub("", s).strip()
    s = _ADMIN_PREFIX_RE.sub("", s).strip()
    s = _ADMIN_SUFFIX_RE.sub("", s).strip()
    return norm_key(s)


def _strip_cemetery_prefix(place: str) -> str:
    """Remove leading cemetery/churchyard name and plot/grave segments from a burial string."""
    s = _PAREN_RE.sub("", (place or "")).strip()
    parts = [p for p in split_place(s) if not _PLOT_HINT_RE.search(p)]
    while len(parts) >= 2 and _CEMETERY_HINT_RE.search(parts[0]):
        parts = parts[1:]
    if len(parts) == 1 and (_CEMETERY_HINT_RE.search(parts[0]) or _PLOT_HINT_RE.search(parts[0])):
        return ""
    return ", ".join(parts)


def _is_residential_intra_place(place: str, geocoder: Geocoder, *, is_living: bool = False) -> bool:
    """Filter out military theaters, multi-location lists, plot numbers, and ungeocodable non-places."""
    if not place:
        return False
    if _NON_RESIDENTIAL_PLACE_RE.search(place) or _PLOT_HINT_RE.search(place) or _COMPOUND_PLACE_RE.search(place):
        return False
    if not is_living:
        ll, _, _, _ = geocoder.resolve(place)
        if ll is None:
            return False
    return True


def parse_place(
    place: str | None,
    geocoder: Geocoder,
) -> dict[str, Any]:
    """Normalize a place string into canonical components and geocoder metadata.

    Returns dict with keys:
      raw, clean, locality, region, country, middle_tokens, ll, label, level, source
    """
    raw = clean_place_key(place or "")
    if not raw or raw.lower() in _UNKNOWN_PLACES:
        return {
            "raw": raw,
            "clean": "",
            "locality": "",
            "region": "",
            "country": "",
            "middle_tokens": (),
            "ll": None,
            "label": None,
            "level": None,
            "source": None,
        }

    # Strip parenthetical hospital/residence notes (e.g. "(The Jamaica Hospital)") and leading qualifiers
    cleaned = _PAREN_RE.sub("", raw).strip()
    cleaned = _QUALIFIER_PREFIX_RE.sub("", cleaned).strip()
    parts = split_place(cleaned)
    c_name, _, c_idx = geocoder._identify_country(parts)
    reg_hit = geocoder._match_gazetteer_region(parts, c_name, c_idx)
    orig_region = reg_hit[1] if reg_hit else ""
    country = c_name or ""
    region = _ADMIN1_CANON.get((norm_key(country), norm_key(orig_region)), orig_region) if (country and orig_region) else orig_region

    # Identify which parts are region / country so we can isolate locality and middle (county/province) tokens
    region_norm = norm_key(region)
    orig_region_norm = norm_key(orig_region)
    country_norm = norm_key(country)
    non_country_parts = parts[:c_idx] if c_idx >= 0 else list(parts)

    # Remove trailing region segment(s)
    remaining: list[str] = []
    for seg in non_country_parts:
        seg_raw = seg.strip()
        seg_clean = _clean_segment(seg_raw)
        if not seg_clean:
            continue
        if region_norm and (
            seg_clean == region_norm
            or seg_clean == orig_region_norm
            or (country_norm and _ADMIN1_CANON.get((country_norm, seg_clean)) == region)
            or (country == "United States" and seg_raw in US_ST and norm_key(US_ST[seg_raw]) == region_norm)
        ):
            continue
        if country_norm and seg_clean == country_norm:
            continue
        remaining.append(seg_clean)

    locality = remaining[0] if remaining else ""
    middle_tokens = tuple(remaining[1:]) if len(remaining) > 1 else ()

    ll, label, level, source = geocoder.resolve(cleaned)
    return {
        "raw": raw,
        "clean": cleaned,
        "locality": locality,
        "region": region,
        "country": country,
        "middle_tokens": middle_tokens,
        "ll": ll,
        "label": label,
        "level": level,
        "source": source,
    }


def places_match(
    p1: str | None,
    p2: str | None,
    geocoder: Geocoder,
    *,
    threshold_km: float = DEFAULT_THRESHOLD_KM,
    parsed1: dict[str, Any] | None = None,
    parsed2: dict[str, Any] | None = None,
) -> tuple[bool, float | None]:
    """Return (is_same_or_within_threshold, distance_km_or_None).

    Handles:
      - Exact/accent/punctuation/county-omission variants ("Olney, IL" vs "Olney, Richland, Illinois, USA")
      - County-vs-town refinement ("Richland County, IL" vs "Olney, Richland, IL")
      - Broader-region/country refinement ("Italy" vs "Ottaviano, Italy"; "New York, USA" vs "Brooklyn, NY")
      - Short-range hospital/suburb hops (< threshold_km) when locality-level coordinates are known
      - Avoids falsely merging two distinct towns that both fell back to the same state/country centroid
    """
    a = parsed1 if parsed1 is not None else parse_place(p1, geocoder)
    b = parsed2 if parsed2 is not None else parse_place(p2, geocoder)

    if not a["clean"] or not b["clean"]:
        return True, None

    if norm_key(a["clean"]) == norm_key(b["clean"]):
        return True, 0.0

    # Compute distance if both have coordinates
    dist: float | None = None
    if a["ll"] and b["ll"]:
        dist = round(haversine_km(a["ll"], b["ll"]), 1)

    same_country = bool(a["country"] and b["country"] and norm_key(a["country"]) == norm_key(b["country"]))
    diff_country = bool(a["country"] and b["country"] and not same_country)
    same_region = bool(a["region"] and b["region"] and norm_key(a["region"]) == norm_key(b["region"]))
    diff_region = bool(a["region"] and b["region"] and not same_region)

    # 0. Locality-level coordinate proximity FIRST (handles coincident historical borders like
    # Prussia vs Saxony-Anhalt, province vs region, hospital births, and cross-border metros like Caracas/Chacao)
    if dist is not None and a["level"] == "locality" and b["level"] == "locality":
        if dist < threshold_km:
            return True, dist

    # 1. Exact locality + compatible region/country (handles "Olney, Illinois" vs "Olney, Richland, Illinois, USA")
    if a["locality"] and b["locality"] and a["locality"] == b["locality"]:
        if not diff_country and not diff_region:
            return True, dist

    # 2. Broader-region or country-only containment (refinement, not a migration)
    # e.g. "Italy" vs "Ottaviano, Campania, Italy", or "New York, United States" vs "Brooklyn, NY"
    if not diff_country:
        if not a["locality"] and not a["region"] and same_country:
            return True, dist
        if not b["locality"] and not b["region"] and same_country:
            return True, dist
        if not a["locality"] and a["region"] and same_region:
            return True, dist
        if not b["locality"] and b["region"] and same_region:
            return True, dist

    # 3. County/province vs town within same region/country
    # e.g. "Richland County, Illinois" (locality="richland") vs "Olney, Richland, Illinois" (middle_tokens=("richland",))
    if not diff_country and not diff_region:
        if a["locality"] and a["locality"] in b["middle_tokens"]:
            return True, dist
        if b["locality"] and b["locality"] in a["middle_tokens"]:
            return True, dist

    if dist is not None and a["level"] == "locality" and b["level"] == "locality":
        return False, dist

    # If one or both fell back to state/country centroid, don't report misleading 0 km between two distinct towns
    report_dist = dist if (diff_country or diff_region) else None
    return False, report_dist


def classify_migration_scope(
    p1: str | None,
    p2: str | None,
    geocoder: Geocoder,
    *,
    parsed1: dict[str, Any] | None = None,
    parsed2: dict[str, Any] | None = None,
) -> str:
    """Return 'country', 'state', or 'city' describing the geographic scope of a move."""
    a = parsed1 if parsed1 is not None else parse_place(p1, geocoder)
    b = parsed2 if parsed2 is not None else parse_place(p2, geocoder)
    if a["country"] and b["country"] and norm_key(a["country"]) != norm_key(b["country"]):
        return "country"
    if a["region"] and b["region"] and norm_key(a["region"]) != norm_key(b["region"]):
        return "state"
    return "city"


def _effective_place(place: str | None, is_living: bool, rules: dict | None) -> str:
    s = clean_place_key(place or "")
    if not s or s.lower() in _UNKNOWN_PLACES:
        return ""
    if is_living:
        red = living_place(s, rules)
        return red if (red and validate_living_career_place(red, rules)) else ""
    return s


def _short_place_label(place: str, geocoder: Geocoder) -> str:
    """Compact human-readable place label for basis text (e.g. 'Olney, IL' or 'Ottaviano, Italy')."""
    info = parse_place(place, geocoder)
    if not info["clean"]:
        return place
    parts = split_place(info["clean"])
    if not info["locality"]:
        if info["region"] and info["country"]:
            return f"{info['region']}, {info['country']}"
        return info["country"] or info["region"] or info["clean"]
    # Keep original casing of leftmost segment
    loc_orig = _PAREN_RE.sub("", parts[0]).strip()
    if info["country"] == "United States" and info["region"]:
        return f"{loc_orig}, {info['region']}"
    if info["country"]:
        return f"{loc_orig}, {info['country']}"
    if info["region"]:
        return f"{loc_orig}, {info['region']}"
    return loc_orig


def _format_date_window(
    lower_yr: int | None,
    upper_yr: int | None,
    *,
    lower_is_birth_only: bool = False,
) -> str:
    if lower_yr and upper_yr:
        if lower_yr > upper_yr:
            return f"bef. {upper_yr}"
        if lower_yr == upper_yr:
            return f"c. {upper_yr}"
        span = upper_yr - lower_yr
        if lower_is_birth_only and span > 20:
            return f"bef. {upper_yr}"
        return f"c. {lower_yr}–{upper_yr}"
    if upper_yr:
        return f"bef. {upper_yr}"
    if lower_yr:
        return f"aft. {lower_yr}"
    return ""


def _parse_year_range(s: str | None) -> tuple[int | None, int | None]:
    if not s:
        return None, None
    yrs = [int(y) for y in re.findall(r"\b(\d{4})\b", str(s))]
    if not yrs:
        return None, None
    return yrs[0], yrs[-1]


def _build_children_map(people: list[dict]) -> dict[str, list[dict]]:
    kids: dict[str, list[dict]] = {}
    for p in people:
        for rel in p.get("parents") or ():
            pid = rel.get("id")
            if pid:
                kids.setdefault(pid, []).append(p)
    return kids


def _migration_covers_place(
    migrations: list[dict],
    target_place: str,
    geocoder: Geocoder,
    *,
    threshold_km: float,
    is_living: bool,
    rules: dict | None,
    before_year: int | None = None,
    include_from: bool = False,
) -> bool:
    """Return True if any existing migration already covers target_place (compatibly timed)."""
    target_parsed = parse_place(target_place, geocoder)
    for m in migrations:
        if not isinstance(m, dict):
            continue
        to_p = _effective_place(m.get("to"), is_living, rules)
        m_lo, _ = _parse_year_range(m.get("date"))
        if to_p and (before_year is None or m_lo is None or m_lo <= before_year + 2):
            matched, _ = places_match(to_p, target_place, geocoder, threshold_km=threshold_km, parsed2=target_parsed)
            if matched:
                return True
        if include_from:
            fr_p = _effective_place(m.get("from"), is_living, rules)
            if fr_p and (before_year is None or m_lo is None or before_year <= m_lo + 2):
                matched, _ = places_match(fr_p, target_place, geocoder, threshold_km=threshold_km, parsed2=target_parsed)
                if matched:
                    return True
    return False


def _parent_place_at_year(
    parent: dict,
    year: int | None,
    geocoder: Geocoder,
    *,
    is_living: bool,
    rules: dict | None,
) -> str:
    """Return parent's latest known place at or before `year` based on birthplace + dated migrations."""
    cur = _effective_place(parent.get("birthplace"), is_living, rules)
    migs = []
    for m in parent.get("migrations") or ():
        if not isinstance(m, dict):
            continue
        to_p = _effective_place(m.get("to"), is_living, rules)
        if not to_p:
            continue
        lo, hi = _parse_year_range(m.get("date"))
        migs.append((lo or hi or 0, to_p))
    migs.sort(key=lambda x: x[0])
    for myr, to_p in migs:
        if myr == 0:
            if year is None and not cur:
                cur = to_p
            continue
        if year is None or myr <= year + 2:
            cur = to_p
    return cur


def _is_military_career(c: dict) -> bool:
    if c.get("category") == "military":
        return True
    text = f"{c.get('role') or ''} {c.get('org') or ''}"
    return bool(_MIL_CAREER_RE.search(text))


def detect_migration_gaps(
    people: list[dict],
    geocoder: Geocoder,
    rules: dict | None = None,
    *,
    threshold_km: float = DEFAULT_THRESHOLD_KM,
    include_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Detect uncovered generational and intra-life migration gaps across people.json.

    Strictly enforces privacy:
      - `under13` / `is_child_person` are excluded.
      - Living adults have all places reduced to State/Region, Country or bare Country.
    """
    by_id = {p["id"]: p for p in people if p.get("id")}
    kids_by_parent = _build_children_map(people)
    gaps: list[dict[str, Any]] = []

    for p in people:
        pid = p.get("id")
        if not pid:
            continue
        if include_ids is not None and pid not in include_ids:
            continue
        if p.get("under13") or is_child_person(p):
            continue

        lv = is_living_privacy(p, rules)
        migs = p.get("migrations") or []
        bp = _effective_place(p.get("birthplace"), lv, rules)
        bp_parsed = parse_place(bp, geocoder) if bp else None

        # 1. Generational gaps: parent's birthplace/last-place -> child's birthplace
        seen_child_dests: list[dict[str, Any]] = []
        children = sorted(
            kids_by_parent.get(pid, ()),
            key=lambda c: (extract_year(c.get("born")) or 9999, c.get("id", "")),
        )
        for ch in children:
            if ch.get("under13") or is_child_person(ch):
                continue
            ch_lv = is_living_privacy(ch, rules)
            # Never leak a living child's town even onto a deceased parent
            ch_bp = _effective_place(ch.get("birthplace"), lv or ch_lv, rules)
            if not ch_bp:
                continue
            ch_yr = extract_year(ch.get("born"))
            parent_loc = _parent_place_at_year(p, ch_yr, geocoder, is_living=lv, rules=rules)
            if not parent_loc:
                continue
            ch_parsed = parse_place(ch_bp, geocoder)
            # Check parent birthplace first so undated migrations don't false-flag pre-move children
            if bp and places_match(bp, ch_bp, geocoder, threshold_km=threshold_km, parsed1=bp_parsed, parsed2=ch_parsed)[0]:
                continue
            matched, dist = places_match(parent_loc, ch_bp, geocoder, threshold_km=threshold_km, parsed2=ch_parsed)
            if matched:
                continue
            if _migration_covers_place(migs, ch_bp, geocoder, threshold_km=threshold_km, is_living=lv, rules=rules, before_year=ch_yr, include_from=True):
                continue
            # Avoid duplicate generational gap rows for multiple children born in the same destination
            already = False
            for prev in seen_child_dests:
                ok, _ = places_match(prev["to_place"], ch_bp, geocoder, threshold_km=threshold_km, parsed2=ch_parsed)
                if ok:
                    prev.setdefault("child_ids", []).append(ch["id"])
                    already = True
                    break
            if already:
                continue
            scope = classify_migration_scope(parent_loc, ch_bp, geocoder, parsed2=ch_parsed)
            gap = {
                "kind": "generational",
                "person_id": pid,
                "person_name": p.get("name", pid),
                "living": lv,
                "child_id": ch["id"],
                "child_ids": [ch["id"]],
                "child_born_year": ch_yr,
                "from_place": parent_loc,
                "to_place": ch_bp,
                "distance_km": dist,
                "scope": scope,
            }
            seen_child_dests.append(gap)
            gaps.append(gap)

        # 2. Intra-life gaps: birthplace -> deathplace / buried / careers / ev places
        if not bp:
            continue
        intra_targets: list[tuple[int, str, str]] = []  # (year_or_9999, kind_label, place)
        if not lv:
            for ev in p.get("ev") or ():
                if not isinstance(ev, dict):
                    continue
                ft = (ev.get("type") or "").strip()
                if ft in ("Migration", "Arrival", "Immigration", "Military"):
                    continue
                pl = _effective_place(ev.get("place"), False, rules)
                if pl and _is_residential_intra_place(pl, geocoder):
                    ey = extract_year(ev.get("date")) or 9998
                    intra_targets.append((ey, f"ev:{ft or 'Event'}", pl))
            for c in p.get("careers") or ():
                if isinstance(c, dict):
                    if _is_military_career(c):
                        continue
                    pl = _effective_place(c.get("place"), False, rules)
                    if pl and _is_residential_intra_place(pl, geocoder):
                        cy, _ = _parse_year_range(c.get("years"))
                        intra_targets.append((cy or 9998, "career", pl))
            dp = _effective_place(p.get("deathplace"), False, rules)
            if dp:
                dy = extract_year(p.get("died")) or 9999
                intra_targets.append((dy, "deathplace", dp))
            elif p.get("buried"):
                bur_clean = _strip_cemetery_prefix(p.get("buried"))
                bur_pl = _effective_place(bur_clean, False, rules)
                if bur_pl and _is_residential_intra_place(bur_pl, geocoder):
                    dy = extract_year(p.get("died")) or 9999
                    intra_targets.append((dy, "buried", bur_pl))
        else:
            for c in p.get("careers") or ():
                if isinstance(c, dict):
                    if _is_military_career(c):
                        continue
                    pl = _effective_place(c.get("place"), True, rules)
                    if pl and _is_residential_intra_place(pl, geocoder, is_living=True):
                        cy, _ = _parse_year_range(c.get("years"))
                        intra_targets.append((cy or 9998, "career", pl))
            for ed in p.get("education") or ():
                if isinstance(ed, dict):
                    pl = _effective_place(ed.get("place"), True, rules)
                    if pl and _is_residential_intra_place(pl, geocoder, is_living=True):
                        ey, _ = _parse_year_range(ed.get("years"))
                        intra_targets.append((ey or 9998, "education", pl))

        intra_targets.sort(key=lambda x: x[0])
        seen_intra: list[str] = []
        for ty, src_kind, pl in intra_targets:
            pl_parsed = parse_place(pl, geocoder)
            matched, dist = places_match(bp, pl, geocoder, threshold_km=threshold_km, parsed1=bp_parsed, parsed2=pl_parsed)
            if matched:
                continue
            if _migration_covers_place(migs, pl, geocoder, threshold_km=threshold_km, is_living=lv, rules=rules):
                continue
            if any(places_match(prev, pl, geocoder, threshold_km=threshold_km, parsed2=pl_parsed)[0] for prev in seen_intra):
                continue
            # Also skip if already captured as a generational gap destination for this person
            if any(places_match(g["to_place"], pl, geocoder, threshold_km=threshold_km, parsed2=pl_parsed)[0] for g in seen_child_dests):
                continue
            seen_intra.append(pl)
            scope = classify_migration_scope(bp, pl, geocoder, parsed1=bp_parsed, parsed2=pl_parsed)
            gaps.append({
                "kind": "intra_life",
                "trigger": src_kind,
                "person_id": pid,
                "person_name": p.get("name", pid),
                "living": lv,
                "year": ty if ty < 9998 else None,
                "from_place": bp,
                "to_place": pl,
                "distance_km": dist,
                "scope": scope,
            })

    return gaps


def infer_migrations(
    people: list[dict],
    geocoder: Geocoder,
    rules: dict | None = None,
    *,
    sources: dict[str, dict] | None = None,
    threshold_km: float = DEFAULT_THRESHOLD_KM,
    include_ids: set[str] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Infer privacy-safe migrations with bounded date windows and human-readable basis strings.

    Returns {person_id: [migration_entry, ...]} containing only newly inferred moves
    not already covered by person["migrations"].
    """
    sources = sources or {}
    kids_by_parent = _build_children_map(people)
    inferred_by_person: dict[str, list[dict[str, Any]]] = {}

    def _is_public_source(sid: str | None) -> bool:
        if not sid or sid not in sources:
            return False
        sdata = sources[sid]
        if is_private_site_source(sid, sdata.get("title", ""), rules):
            return False
        if "private_archive" in (str(sdata.get("url") or "") + str(sdata.get("local_file") or "")).lower():
            return False
        return True

    for p in people:
        pid = p.get("id")
        if not pid:
            continue
        if include_ids is not None and pid not in include_ids:
            continue
        if p.get("under13") or is_child_person(p):
            continue

        lv = is_living_privacy(p, rules)
        bp = _effective_place(p.get("birthplace"), lv, rules)
        if not bp:
            continue

        born_yr = extract_year(p.get("born"))
        died_yr = None if lv else extract_year(p.get("died"))
        existing_migs = [m for m in (p.get("migrations") or ()) if isinstance(m, dict)]

        # Build chronological anchors:
        # (sort_year, priority, kind, place, exact_year_or_None, label_detail, source_id_or_None)
        # priority: 0=birth, 1=existing_mig, 2=marriage, 3=child, 4=career/ev, 5=death/burial
        anchors: list[tuple[int, int, str, str, int | None, str, str | None]] = []

        for m in existing_migs:
            to_p = _effective_place(m.get("to"), lv, rules)
            if not to_p:
                continue
            lo, hi = _parse_year_range(m.get("date"))
            myr = lo or hi
            anchors.append((myr or 9990, 1, "existing_mig", to_p, myr, "existing migration", None))

        if not lv:
            for ev in p.get("ev") or ():
                if not isinstance(ev, dict):
                    continue
                ft = (ev.get("type") or "").strip()
                if ft in ("Migration", "Arrival", "Immigration", "Military"):
                    continue
                pl = _effective_place(ev.get("place"), False, rules)
                if not pl or not _is_residential_intra_place(pl, geocoder):
                    continue
                ey = extract_year(ev.get("date"))
                prio = 2 if ft == "Marriage" else 4
                anchors.append((ey or 9995, prio, f"ev:{ft or 'Event'}", pl, ey, ft.lower() or "record", None))

            for c in p.get("careers") or ():
                if not isinstance(c, dict) or _is_military_career(c):
                    continue
                pl = _effective_place(c.get("place"), False, rules)
                if not pl or not _is_residential_intra_place(pl, geocoder):
                    continue
                cy, _ = _parse_year_range(c.get("years"))
                src = c.get("source") if _is_public_source(c.get("source")) else None
                role = (c.get("role") or "career").strip()
                anchors.append((cy or 9995, 4, "career", pl, cy, f"career ({role})", src))
        else:
            for c in p.get("careers") or ():
                if not isinstance(c, dict) or _is_military_career(c):
                    continue
                pl = _effective_place(c.get("place"), True, rules)
                if not pl or not _is_residential_intra_place(pl, geocoder, is_living=True):
                    continue
                cy, _ = _parse_year_range(c.get("years"))
                src = c.get("source") if _is_public_source(c.get("source")) else None
                anchors.append((cy or 9995, 4, "career", pl, cy, "career record", src))

        for ch in kids_by_parent.get(pid, ()):
            if ch.get("under13") or is_child_person(ch):
                continue
            ch_lv = is_living_privacy(ch, rules)
            ch_bp = _effective_place(ch.get("birthplace"), lv or ch_lv, rules)
            if not ch_bp:
                continue
            ch_yr = extract_year(ch.get("born"))
            anchors.append((ch_yr or 9994, 3, "child", ch_bp, ch_yr, "child born", None))

        if not lv:
            dp = _effective_place(p.get("deathplace"), False, rules)
            if dp:
                anchors.append((died_yr or 9999, 5, "death", dp, died_yr, "died", None))
            elif p.get("buried"):
                bur_pl = _effective_place(_strip_cemetery_prefix(p.get("buried")), False, rules)
                if bur_pl and _is_residential_intra_place(bur_pl, geocoder):
                    anchors.append((died_yr or 9999, 5, "buried", bur_pl, died_yr, "buried", None))

        if not anchors:
            continue

        anchors.sort(key=lambda x: (x[0], x[1]))

        cur_place = bp
        cur_parsed = parse_place(bp, geocoder)
        last_yr_in_cur: int | None = born_yr
        last_kind_in_cur = "birth"
        inferred_list: list[dict[str, Any]] = []

        for _, _, kind, pl, yr, detail, src_id in anchors:
            pl_parsed = parse_place(pl, geocoder)
            matched, _ = places_match(cur_place, pl, geocoder, threshold_km=threshold_km, parsed1=cur_parsed, parsed2=pl_parsed)
            if matched:
                if yr is not None and (last_yr_in_cur is None or yr >= last_yr_in_cur):
                    last_yr_in_cur = yr
                    if kind != "birth":
                        last_kind_in_cur = kind
                continue

            if kind == "existing_mig":
                cur_place = pl
                cur_parsed = pl_parsed
                last_yr_in_cur = yr
                last_kind_in_cur = "existing_mig"
                continue

            # Skip if already covered by an existing migration on this person
            if _migration_covers_place(existing_migs, pl, geocoder, threshold_km=threshold_km, is_living=lv, rules=rules, before_year=yr):
                cur_place = pl
                cur_parsed = pl_parsed
                last_yr_in_cur = yr
                last_kind_in_cur = kind
                continue

            # Skip if already inferred a move to this same destination in this pass
            if any(places_match(prev["to"], pl, geocoder, threshold_km=threshold_km, parsed2=pl_parsed)[0] for prev in inferred_list):
                cur_place = pl
                cur_parsed = pl_parsed
                if yr is not None:
                    last_yr_in_cur = yr
                continue

            date_str = _format_date_window(
                last_yr_in_cur,
                yr,
                lower_is_birth_only=(last_kind_in_cur == "birth"),
            )

            from_lbl = cur_place if lv else _short_place_label(cur_place, geocoder)
            to_lbl = pl if lv else _short_place_label(pl, geocoder)

            if last_kind_in_cur == "child" and last_yr_in_cur:
                prefix = "Older child" if kind == "child" else "Child"
                origin_clause = f"{prefix} born in {from_lbl} ({last_yr_in_cur})"
            elif last_kind_in_cur == "birth":
                origin_clause = f"Born in {from_lbl}" + (f" ({last_yr_in_cur})" if last_yr_in_cur else "")
            elif last_kind_in_cur == "ev:Marriage":
                origin_clause = f"Married in {from_lbl}" + (f" ({last_yr_in_cur})" if last_yr_in_cur else "")
            else:
                origin_clause = f"In {from_lbl}" + (f" ({last_yr_in_cur})" if last_yr_in_cur else "")

            if kind == "child":
                dest_clause = ("younger child" if last_kind_in_cur == "child" else "child") + f" born in {to_lbl}" + (f" ({yr})" if yr else "")
            elif kind == "death":
                dest_clause = f"died in {to_lbl}" + (f" ({yr})" if yr else "")
            elif kind == "buried":
                dest_clause = f"buried in {to_lbl}" + (f" ({yr})" if yr else "")
            elif kind == "career":
                dest_clause = f"recorded in {to_lbl}" + (f" ({yr})" if yr else "")
            else:
                dest_clause = f"{detail} in {to_lbl}" + (f" ({yr})" if yr else "")

            basis = f"{origin_clause}; {dest_clause}."

            # Extra safety check for living people: ensure basis passes PII/city-leak validator
            # (use colon separator so capitalized words before 'State, Country' never trip regex heuristics)
            if lv and check_living_pii_text(basis, f"{pid}.migrations.basis", rules):
                basis = f"Origin: {cur_place}; later record: {pl}."

            status = "probable" if (kind == "career" and src_id) else "inferred"
            entry: dict[str, Any] = {
                "date": date_str,
                "from": cur_place,
                "to": pl,
                "status": status,
                "basis": basis,
            }
            if src_id:
                entry["sources"] = [src_id]

            inferred_list.append(entry)
            cur_place = pl
            cur_parsed = pl_parsed
            last_yr_in_cur = yr
            last_kind_in_cur = kind

        if inferred_list:
            inferred_by_person[pid] = inferred_list

    return inferred_by_person


def validate_person_migrations(
    person: dict,
    sources: dict[str, dict],
    rules: dict | None = None,
) -> list[str]:
    """Validate person["migrations"] schema, source references, and living/under13 privacy rules."""
    errs: list[str] = []
    pid = person.get("id", "?")
    migs = person.get("migrations")
    if not migs:
        return errs

    if not isinstance(migs, list):
        errs.append(f"{pid}.migrations must be a list")
        return errs

    if person.get("under13") or is_child_person(person):
        errs.append(f"Privacy violation: child/under13 person {pid} cannot have migrations")
        return errs

    lv = is_living_privacy(person, rules)

    for idx, m in enumerate(migs):
        if not isinstance(m, dict):
            errs.append(f"{pid}.migrations[{idx}] must be an object")
            continue
        fr = (m.get("from") or "").strip()
        to = (m.get("to") or "").strip()
        if not fr and not to:
            errs.append(f"{pid}.migrations[{idx}] must specify 'from' and/or 'to'")

        st = m.get("status")
        if st is not None and st not in _VALID_MIGRATION_STATUSES:
            errs.append(f"{pid}.migrations[{idx}] has invalid status: {st!r} (expected one of {MIGRATION_STATUSES})")

        m_sources = m.get("sources")
        if m_sources is not None:
            if not isinstance(m_sources, list):
                errs.append(f"{pid}.migrations[{idx}].sources must be a list")
            else:
                for sid in m_sources:
                    if not isinstance(sid, str) or sid not in sources:
                        errs.append(f"{pid}.migrations[{idx}] references unknown source: {sid!r}")
                    else:
                        sdata = sources[sid]
                        if (
                            is_private_site_source(sid, sdata.get("title", ""), rules)
                            or "private_archive" in (str(sdata.get("url") or "") + str(sdata.get("local_file") or "")).lower()
                        ):
                            errs.append(f"{pid}.migrations[{idx}] cites private source: {sid!r}")

        if lv:
            dt = (m.get("date") or "").strip()
            if dt and MONTH_RE.search(dt):
                errs.append(f"Privacy violation: living {pid}.migrations[{idx}].date={dt!r} contains month/day")
            for fld, val in (("from", fr), ("to", to)):
                if val and not validate_living_career_place(val, rules):
                    errs.append(
                        f"Privacy violation: living {pid}.migrations[{idx}].{fld}={val!r} "
                        "must be State/Region, Country or bare Country"
                    )
            for fld in ("from", "to", "basis", "date"):
                val = m.get(fld)
                if val:
                    val_s = str(val)
                    for msg in check_living_pii_text(val_s, f"{pid}.migrations[{idx}].{fld}", rules):
                        errs.append(f"Privacy violation: living {msg} ({val_s!r})")

    return errs


def merge_migrations_list(
    existing: list[dict],
    incoming: list[dict],
    geocoder: Geocoder | None = None,
    *,
    threshold_km: float = DEFAULT_THRESHOLD_KM,
) -> tuple[list[dict], int, int]:
    """Merge incoming migrations into existing without duplicates; upgrades lower status to higher status.

    Returns (merged_list, added_count, upgraded_count).
    """
    out = [dict(m) for m in existing if isinstance(m, dict)]
    added = 0
    upgraded = 0

    def _same_route(a: dict, b: dict) -> bool:
        a_fr, a_to = (a.get("from") or "").strip(), (a.get("to") or "").strip()
        b_fr, b_to = (b.get("from") or "").strip(), (b.get("to") or "").strip()
        if geocoder is not None:
            to_ok = (not a_to and not b_to) or (bool(a_to and b_to) and places_match(a_to, b_to, geocoder, threshold_km=threshold_km)[0])
            fr_ok = (not a_fr or not b_fr) or places_match(a_fr, b_fr, geocoder, threshold_km=threshold_km)[0]
            return to_ok and fr_ok
        return fold(a_to) == fold(b_to) and (not a_fr or not b_fr or fold(a_fr) == fold(b_fr))

    for inc in incoming:
        if not isinstance(inc, dict):
            continue
        inc_rank = _STATUS_RANK.get(inc.get("status") or "confirmed", 2)
        matched_idx = None
        for idx, cur in enumerate(out):
            if _same_route(cur, inc):
                matched_idx = idx
                break
        if matched_idx is None:
            out.append(dict(inc))
            added += 1
        else:
            cur = out[matched_idx]
            cur_rank = _STATUS_RANK.get(cur.get("status") or "confirmed", 2)
            if inc_rank > cur_rank:
                merged = dict(cur)
                merged.update(inc)
                # Merge sources lists cleanly
                srcs = list(dict.fromkeys((cur.get("sources") or []) + (inc.get("sources") or [])))
                if srcs:
                    merged["sources"] = srcs
                out[matched_idx] = merged
                upgraded += 1
            elif inc_rank == cur_rank:
                # Enrich missing date/basis/sources without overwriting existing confirmed values
                changed = False
                if not cur.get("date") and inc.get("date"):
                    cur["date"] = inc["date"]
                    changed = True
                if not cur.get("basis") and inc.get("basis"):
                    cur["basis"] = inc["basis"]
                    changed = True
                if inc.get("sources"):
                    merged_srcs = list(dict.fromkeys((cur.get("sources") or []) + list(inc["sources"])))
                    if merged_srcs != (cur.get("sources") or []):
                        cur["sources"] = merged_srcs
                        changed = True
                if changed:
                    upgraded += 1

    return out, added, upgraded


def build_inference_patch(
    inferred_by_person: dict[str, list[dict[str, Any]]],
    *,
    note: str = "Auto-inferred migrations via migrations.py",
) -> dict[str, Any]:
    """Convert inferred_by_person into a patch JSON accepted by `research.py apply`."""
    upsert = []
    for pid, migs in sorted(inferred_by_person.items()):
        if not migs:
            continue
        item: dict[str, Any] = {"id": pid, "migrations": migs}
        srcs: list[str] = []
        for m in migs:
            for sid in m.get("sources") or ():
                if sid not in srcs:
                    srcs.append(sid)
        if srcs:
            item["sources"] = srcs
        upsert.append(item)
    return {
        "upsert_people": upsert,
        "search_log_note": note,
    }


def summarize_migrations(
    data_dir: pathlib.Path,
    *,
    threshold_km: float = DEFAULT_THRESHOLD_KM,
    include_ids: set[str] | None = None,
) -> dict[str, Any]:
    """High-level summary of documented, probable, inferred migrations & open gaps."""
    _, rules = load_site_and_rules(data_dir)
    people = json.loads((data_dir / "people.json").read_text(encoding="utf-8"))
    gc = Geocoder(data_dir, rules)

    confirmed = 0
    probable = 0
    inferred = 0
    people_with_migs = 0
    for p in people:
        if include_ids is not None and p.get("id") not in include_ids:
            continue
        migs = p.get("migrations") or []
        if migs:
            people_with_migs += 1
        for m in migs:
            if not isinstance(m, dict):
                continue
            st = m.get("status") or "confirmed"
            if st == "inferred":
                inferred += 1
            elif st == "probable":
                probable += 1
            else:
                confirmed += 1

    gaps = detect_migration_gaps(people, gc, rules, threshold_km=threshold_km, include_ids=include_ids)
    return {
        "people_with_migrations": people_with_migs,
        "confirmed": confirmed,
        "probable": probable,
        "inferred": inferred,
        "total_migrations": confirmed + probable + inferred,
        "gaps_total": len(gaps),
        "gaps_generational": sum(1 for g in gaps if g["kind"] == "generational"),
        "gaps_intra_life": sum(1 for g in gaps if g["kind"] == "intra_life"),
        "gaps_by_scope": {
            "country": sum(1 for g in gaps if g["scope"] == "country"),
            "state": sum(1 for g in gaps if g["scope"] == "state"),
            "city": sum(1 for g in gaps if g["scope"] == "city"),
        },
    }
