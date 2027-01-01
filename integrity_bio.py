"""Biological, chronological, cycle, and pedigree-collapse integrity checks.

Pure Python stdlib module (zero external dependencies, zero import-time side effects).
Used by check_integrity.py and tools/gedcom.py.
"""
from __future__ import annotations

import calendar
from collections import deque
from dataclasses import dataclass
import datetime
import re
from typing import Any

SUPPORTED_BIO_ALLOW_CODES = frozenset({
    "death_before_birth",
    "lifespan",
    "posthumous",
    "parent_age",
    "marriage_date",
    "all",
})

_MONTH_MAP: dict[str, int] = {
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

_SKIPPABLE_VALUES = frozenset({
    "", "?", "??", "???", "????",
    "living", "living?",
    "unknown", "unk", "undated", "n/a", "none",
})

_APPROX_PREFIX_RE = re.compile(
    r"^(?:(?:c\.|ca\.|circa|abt\.?|about|approx\.?|est\.?|bapt(?:ized|ised)?\.?|bap\.?)\s+|(?:c\.?|ca\.?|~)\s*(?=\d))(.+)$",
    re.I,
)
_BOUNDED_RE = re.compile(
    r"^(?:(before|bef\.?|prior\s+to|<)|(after|aft\.?|from|since|>))\s+(.+)$",
    re.I,
)
_BETWEEN_RE = re.compile(r"^(?:between|bet\.?)\s+(.+?)\s+and\s+(.+)$", re.I)
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{1,2}(?:-\d{1,2})?$")
_RANGE_DASH_RE = re.compile(r"^(.+?)\s*[–—]\s*(.+)$")
_RANGE_HYPHEN_RE = re.compile(r"^(.+?)(?:\s+-\s+|\s*-\s*(?=\d{4}s?$))(.+)$")

_DECADE_RE = re.compile(r"^(\d{3}0)s$", re.I)
_ISO_DAY_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_ISO_MONTH_RE = re.compile(r"^(\d{4})-(\d{1,2})$")
_DOT_DMY_RE = re.compile(r"^(?:(?:родился|родилась|нар\.?)\s+)?(\d{1,2})\.(\d{1,2})\.(\d{4})$", re.I)
_CJK_DATE_RE = re.compile(r"^(?:生于|生於)?\s*(\d{4})\s*年(?:\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?)?$")
_WAREKI_BASE = {"明治": 1867, "大正": 1911, "昭和": 1925, "平成": 1988, "令和": 2018}
_WAREKI_DATE_RE = re.compile(r"^(明治|大正|昭和|平成|令和)\s*(元|\d{1,2})\s*年(?:\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?)?$")
_CYR_MONTHS = {
    "января": 1, "январь": 1, "січня": 1, "февраля": 2, "февраль": 2, "лютого": 2,
    "марта": 3, "март": 3, "березня": 3, "апреля": 4, "апрель": 4, "квітня": 4,
    "мая": 5, "май": 5, "травня": 5, "июня": 6, "июнь": 6, "червня": 6,
    "июля": 7, "июль": 7, "липня": 7, "августа": 8, "август": 8, "серпня": 8,
    "сентября": 9, "сентябрь": 9, "вересня": 9, "октября": 10, "октябрь": 10, "жовтня": 10,
    "ноября": 11, "ноябрь": 11, "листопада": 11, "декабря": 12, "декабрь": 12, "грудня": 12,
}
_CYR_DMY_RE = re.compile(r"^(\d{1,2})\s+([а-яёіїєґ]+)\s+(\d{4})(?:\s*г\.?)?$", re.I)
_THAI_BE_YEAR_RE = re.compile(r"^(?:พ\.ศ\.|B\.?E\.?)\s*(2[456]\d{2})$", re.I)
_HU_YMD_RE = re.compile(r"^(\d{4})\.\s*([^\W\d_]+)\s+(\d{1,2})\.?$", re.I)
_DMY_RE = re.compile(r"^(\d{1,2})(?:st|nd|rd|th|\.)?\s+(?:de\s+|ב-?)?([^\W\d_]+)\.?(?:\s+de)?\s+(\d{4})$", re.I)
_MDY_RE = re.compile(r"^([^\W\d_]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,|\s)\s*(\d{4})$", re.I)
_MY_RE = re.compile(r"^([^\W\d_]+)\.?,?(?:\s+de)?\s+(\d{4})$", re.I)
_YEAR_RE = re.compile(r"^(\d{4})$")


@dataclass(frozen=True)
class ParsedDate:
    min_date: datetime.date | None   # None = open-ended ("before ...")
    max_date: datetime.date | None   # None = open-ended ("after ...")
    exact_level: str                 # "day" | "month" | "year" | "decade" | "range" | "bounded"
    approx: bool                     # True for c./ca./circa/abt/about/~


def _shift_years(d: datetime.date, delta: int) -> datetime.date:
    y = max(1, min(9999, d.year + delta))
    last_day = calendar.monthrange(y, d.month)[1]
    return datetime.date(y, d.month, min(d.day, last_day))


def _add_one_year(d: datetime.date) -> datetime.date:
    return _shift_years(d, 1)


def _int_age(earlier: datetime.date, later: datetime.date) -> int:
    return later.year - earlier.year - ((later.month, later.day) < (earlier.month, earlier.day))


def _is_skippable_date_str(raw: str | None) -> bool:
    if raw is None:
        return True
    if not isinstance(raw, str):
        return False
    return raw.strip().lower() in _SKIPPABLE_VALUES


def _parse_single_or_decade(text: str, inherited_approx: bool = False) -> ParsedDate | None:
    s = re.sub(r"\s+", " ", text.strip())
    if not s:
        return None
    approx = inherited_approx
    while True:
        m_ap = _APPROX_PREFIX_RE.match(s)
        if not m_ap:
            break
        approx = True
        s = m_ap.group(1).strip()

    min_d: datetime.date | None = None
    max_d: datetime.date | None = None
    exact_level = ""

    try:
        m = _DECADE_RE.match(s)
        if m:
            y = int(m.group(1))
            if y < 1 or y > 9990:
                return None
            min_d = datetime.date(y, 1, 1)
            max_d = datetime.date(y + 9, 12, 31)
            exact_level = "decade"
        elif m := _ISO_DAY_RE.match(s):
            y, mo, da = int(m.group(1)), int(m.group(2)), int(m.group(3))
            d = datetime.date(y, mo, da)
            min_d = max_d = d
            exact_level = "day"
        elif m := _ISO_MONTH_RE.match(s):
            y, mo = int(m.group(1)), int(m.group(2))
            if not 1 <= mo <= 12:
                return None
            last_day = calendar.monthrange(y, mo)[1]
            min_d = datetime.date(y, mo, 1)
            max_d = datetime.date(y, mo, last_day)
            exact_level = "month"
        elif m := _DOT_DMY_RE.match(s):
            da, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            d = datetime.date(y, mo, da)
            min_d = max_d = d
            exact_level = "day"
        elif m := _CJK_DATE_RE.match(s):
            y = int(m.group(1))
            if m.group(2) and m.group(3):
                d = datetime.date(y, int(m.group(2)), int(m.group(3)))
                min_d = max_d = d
                exact_level = "day"
            elif m.group(2):
                mo = int(m.group(2))
                last_day = calendar.monthrange(y, mo)[1]
                min_d = datetime.date(y, mo, 1)
                max_d = datetime.date(y, mo, last_day)
                exact_level = "month"
            else:
                min_d = datetime.date(y, 1, 1)
                max_d = datetime.date(y, 12, 31)
                exact_level = "year"
        elif m := _WAREKI_DATE_RE.match(s):
            y = _WAREKI_BASE[m.group(1)] + (1 if m.group(2) == "元" else int(m.group(2)))
            if m.group(3) and m.group(4):
                d = datetime.date(y, int(m.group(3)), int(m.group(4)))
                min_d = max_d = d
                exact_level = "day"
            elif m.group(3):
                mo = int(m.group(3))
                last_day = calendar.monthrange(y, mo)[1]
                min_d = datetime.date(y, mo, 1)
                max_d = datetime.date(y, mo, last_day)
                exact_level = "month"
            else:
                min_d = datetime.date(y, 1, 1)
                max_d = datetime.date(y, 12, 31)
                exact_level = "year"
        elif m := _CYR_DMY_RE.match(s):
            da, mon_s, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
            mo = _CYR_MONTHS.get(mon_s)
            if mo is None:
                return None
            d = datetime.date(y, mo, da)
            min_d = max_d = d
            exact_level = "day"
        elif m := _THAI_BE_YEAR_RE.match(s):
            y = int(m.group(1)) - 543
            min_d = datetime.date(y, 1, 1)
            max_d = datetime.date(y, 12, 31)
            exact_level = "year"
        elif m := _HU_YMD_RE.match(s):
            y, mon_s, da = int(m.group(1)), m.group(2).lower(), int(m.group(3))
            mo = _MONTH_MAP.get(mon_s)
            if mo is None:
                return None
            d = datetime.date(y, mo, da)
            min_d = max_d = d
            exact_level = "day"
        elif m := _DMY_RE.match(s):
            da, mon_s, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
            mo = _MONTH_MAP.get(mon_s)
            if mo is None:
                return None
            if y >= 2400 and any("\u0e00" <= c <= "\u0e7f" for c in mon_s):
                y -= 543
            d = datetime.date(y, mo, da)
            min_d = max_d = d
            exact_level = "day"
        elif m := _MDY_RE.match(s):
            mon_s, da, y = m.group(1).lower(), int(m.group(2)), int(m.group(3))
            mo = _MONTH_MAP.get(mon_s)
            if mo is None:
                return None
            d = datetime.date(y, mo, da)
            min_d = max_d = d
            exact_level = "day"
        elif m := _MY_RE.match(s):
            mon_s, y = m.group(1).lower(), int(m.group(2))
            mo = _MONTH_MAP.get(mon_s)
            if mo is None:
                return None
            last_day = calendar.monthrange(y, mo)[1]
            min_d = datetime.date(y, mo, 1)
            max_d = datetime.date(y, mo, last_day)
            exact_level = "month"
        elif m := _YEAR_RE.match(s):
            y = int(m.group(1))
            if 5000 <= y <= 5999:
                y -= 3760
            min_d = datetime.date(y, 1, 1)
            max_d = datetime.date(y, 12, 31)
            exact_level = "year"
        else:
            return None
    except ValueError:
        return None

    if approx and min_d is not None and max_d is not None:
        min_d = _shift_years(min_d, -5)
        max_d = _shift_years(max_d, 5)

    return ParsedDate(min_date=min_d, max_date=max_d, exact_level=exact_level, approx=approx)


def parse_genealogy_date(raw: str | None) -> ParsedDate | None:
    """Parse a genealogy date string into a bounded or open-ended ParsedDate interval."""
    if not raw or not isinstance(raw, str):
        return None
    s = re.sub(r"\s+", " ", raw.strip())
    if not s or s.lower() in _SKIPPABLE_VALUES:
        return None

    approx = False
    while True:
        m_ap = _APPROX_PREFIX_RE.match(s)
        if not m_ap:
            break
        approx = True
        s = m_ap.group(1).strip()

    m_bnd = _BOUNDED_RE.match(s)
    if m_bnd:
        is_before = bool(m_bnd.group(1))
        rest = m_bnd.group(3).strip()
        inner = _parse_single_or_decade(rest, inherited_approx=approx)
        if inner is None:
            return None
        if is_before:
            return ParsedDate(min_date=None, max_date=inner.max_date, exact_level="bounded", approx=inner.approx)
        return ParsedDate(min_date=inner.min_date, max_date=None, exact_level="bounded", approx=inner.approx)

    m_bet = _BETWEEN_RE.match(s)
    if m_bet:
        lhs = _parse_single_or_decade(m_bet.group(1), inherited_approx=False)
        rhs = _parse_single_or_decade(m_bet.group(2), inherited_approx=False)
        if lhs is None or rhs is None or lhs.min_date is None or rhs.max_date is None:
            return None
        if lhs.min_date > rhs.max_date:
            return None
        return ParsedDate(
            min_date=lhs.min_date,
            max_date=rhs.max_date,
            exact_level="range",
            approx=approx or lhs.approx or rhs.approx,
        )

    if not _ISO_DATE_RE.match(s):
        m_rng = _RANGE_DASH_RE.match(s) or _RANGE_HYPHEN_RE.match(s)
        if m_rng:
            lhs = _parse_single_or_decade(m_rng.group(1), inherited_approx=False)
            rhs = _parse_single_or_decade(m_rng.group(2), inherited_approx=False)
            if lhs is not None and rhs is not None and lhs.min_date is not None and rhs.max_date is not None:
                if lhs.min_date > rhs.max_date:
                    return None
                return ParsedDate(
                    min_date=lhs.min_date,
                    max_date=rhs.max_date,
                    exact_level="range",
                    approx=approx or lhs.approx or rhs.approx,
                )

    return _parse_single_or_decade(s, inherited_approx=approx)


def _is_bio_allowed(pid: str, code: str, by_id: dict[str, dict], rules: dict | None) -> bool:
    for cfg in (by_id.get(pid, {}).get("bio_allow"), ((rules or {}).get("bio_allowlist") or {}).get(pid)):
        if cfg is True:
            return True
        if isinstance(cfg, str) and cfg in (code, "all"):
            return True
        if isinstance(cfg, (list, tuple, set)) and (code in cfg or "all" in cfg):
            return True
    return False


def _detect_cycles_and_pedigree_collapse(
    people: list[dict],
    by_id: dict[str, dict],
    site: dict | None,
    rules: dict | None,
    errors: list[str],
    infos: list[str],
) -> None:
    UNVISITED, VISITING, DONE = 0, 1, 2
    color: dict[str, int] = {}
    reported_cycles: set[tuple[str, ...]] = set()

    def _valid_parent_ids(pid: str) -> list[str]:
        seen_p: set[str] = set()
        out: list[str] = []
        for rel in by_id[pid].get("parents") or ():
            if isinstance(rel, dict):
                rid = rel.get("id")
                if isinstance(rid, str) and rid in by_id and rid not in seen_p:
                    seen_p.add(rid)
                    out.append(rid)
        return out

    # 1. Global iterative 3-color DFS for cycle errors
    for start_id in by_id:
        if color.get(start_id, UNVISITED) != UNVISITED:
            continue
        path = [start_id]
        path_idx = {start_id: 0}
        color[start_id] = VISITING
        iters = [_valid_parent_ids(start_id)]
        pos = [0]
        while path:
            u = path[-1]
            plist = iters[-1]
            idx = pos[-1]
            if idx < len(plist):
                v = plist[idx]
                pos[-1] = idx + 1
                st = color.get(v, UNVISITED)
                if st == VISITING:
                    c_start = path_idx[v]
                    cyc = tuple(path[c_start:] + [v])
                    if cyc not in reported_cycles:
                        reported_cycles.add(cyc)
                        errors.append(f"Cycle in parent graph involving {' -> '.join(cyc)}")
                elif st == UNVISITED:
                    color[v] = VISITING
                    path_idx[v] = len(path)
                    path.append(v)
                    iters.append(_valid_parent_ids(v))
                    pos.append(0)
            else:
                color[u] = DONE
                path.pop()
                path_idx.pop(u, None)
                iters.pop()
                pos.pop()

    # 2. Root resolution for pedigree-collapse reporting
    raw_roots = (rules or {}).get("direct_roots") or (site or {}).get("root_ids") or []
    roots: list[str] = []
    seen_roots: set[str] = set()
    for rid in raw_roots:
        if isinstance(rid, str) and rid in by_id and rid not in seen_roots:
            seen_roots.add(rid)
            roots.append(rid)
    if not roots and by_id:
        gens = [p["gen"] for p in people if isinstance(p, dict) and p.get("id") in by_id and isinstance(p.get("gen"), int)]
        if gens:
            min_gen = min(gens)
            for p in people:
                if isinstance(p, dict) and p.get("id") in by_id and p.get("gen") == min_gen and p["id"] not in seen_roots:
                    seen_roots.add(p["id"])
                    roots.append(p["id"])
        if not roots:
            first_id = next(iter(by_id))
            roots.append(first_id)

    # 3. Per-root cycle-safe DAG traversal & path-count merge detection
    for r in roots:
        # Local 3-color DFS from r guarantees r has in-degree 0 in the cycle-broken DAG
        l_color: dict[str, int] = {r: VISITING}
        l_path = [r]
        l_iters = [_valid_parent_ids(r)]
        l_pos = [0]
        dag_parents: dict[str, list[str]] = {}
        while l_path:
            u = l_path[-1]
            plist = l_iters[-1]
            idx = l_pos[-1]
            if idx < len(plist):
                v = plist[idx]
                l_pos[-1] = idx + 1
                st = l_color.get(v, UNVISITED)
                if st == VISITING:
                    # Skip cycle back-edge in this root's ancestor DAG
                    continue
                dag_parents.setdefault(u, []).append(v)
                if st == UNVISITED:
                    l_color[v] = VISITING
                    l_path.append(v)
                    l_iters.append(_valid_parent_ids(v))
                    l_pos.append(0)
            else:
                l_color[u] = DONE
                dag_parents.setdefault(u, [])
                l_path.pop()
                l_iters.pop()
                l_pos.pop()

        nodes_in_dag = set(dag_parents.keys())
        children_in_dag: dict[str, list[str]] = {u: [] for u in nodes_in_dag}
        in_deg: dict[str, int] = {u: 0 for u in nodes_in_dag}
        for u, pars in dag_parents.items():
            for v in pars:
                children_in_dag[v].append(u)
                in_deg[v] += 1

        paths: dict[str, int] = {u: 0 for u in nodes_in_dag}
        paths[r] = 1
        q = deque([r])
        bfs_order: list[str] = []
        while q:
            u = q.popleft()
            bfs_order.append(u)
            for v in dag_parents.get(u, ()):
                paths[v] += paths[u]
                in_deg[v] -= 1
                if in_deg[v] == 0:
                    q.append(v)

        r_name = by_id[r].get("name") or r
        for a in bfs_order:
            if a != r and len(children_in_dag.get(a, ())) >= 2 and paths.get(a, 0) >= 2:
                a_name = by_id[a].get("name") or a
                infos.append(
                    f"[INFO] Pedigree collapse: {a_name} ({a}) appears on {paths[a]} paths in {r_name}'s ancestor DAG"
                )


def check_bio_and_chronology(
    people: list[dict],
    site: dict | None = None,
    rules: dict | None = None,
) -> tuple[list[str], list[str], list[str]]:
    """Run biological, chronological, cycle, and pedigree-collapse checks.

    Returns (errors, warnings, infos).
    """
    errors: list[str] = []
    warnings: list[str] = []
    infos: list[str] = []

    if not isinstance(people, list) or not people:
        return errors, warnings, infos

    by_id: dict[str, dict] = {}
    for p in people:
        if isinstance(p, dict) and p.get("id"):
            by_id[p["id"]] = p

    today_year = datetime.date.today().year
    parsed_born: dict[str, ParsedDate | None] = {}
    parsed_died: dict[str, ParsedDate | None] = {}

    # Parse birth & death dates and flag invalid/unparseable calendar dates
    for pid, p in by_id.items():
        pname = p.get("name") or pid
        raw_b = p.get("born")
        if raw_b is not None and not _is_skippable_date_str(raw_b):
            pb = parse_genealogy_date(raw_b) if isinstance(raw_b, str) else None
            if pb is None:
                warnings.append(f"Invalid or unparseable birth date for {pname} ({pid}): {raw_b!r}")
            parsed_born[pid] = pb
        else:
            parsed_born[pid] = None

        raw_d = p.get("died")
        if raw_d is not None and not _is_skippable_date_str(raw_d):
            pd = parse_genealogy_date(raw_d) if isinstance(raw_d, str) else None
            if pd is None:
                warnings.append(f"Invalid or unparseable death date for {pname} ({pid}): {raw_d!r}")
            parsed_died[pid] = pd
        else:
            parsed_died[pid] = None

    # Per-person checks: death before birth, lifespan, stale living, marriage dates
    for pid, p in by_id.items():
        pname = p.get("name") or pid
        b = parsed_born[pid]
        d = parsed_died[pid]

        if b and d and b.min_date and d.max_date and d.max_date < b.min_date:
            if not _is_bio_allowed(pid, "death_before_birth", by_id, rules):
                errors.append(
                    f"Biological chronology error (death_before_birth): {pname} ({pid}) "
                    f"died ({p.get('died')!r}) earlier than birth ({p.get('born')!r})"
                )

        if not _is_bio_allowed(pid, "lifespan", by_id, rules):
            if b and d and b.max_date and d.min_date:
                min_age = _int_age(b.max_date, d.min_date)
                if min_age > 110:
                    errors.append(
                        f"Biological error (lifespan): {pname} ({pid}) lifespan at least {min_age} years "
                        f"({p.get('born')!r}–{p.get('died')!r}, > 110)"
                    )
                elif min_age > 105:
                    warnings.append(
                        f"Biological warning (lifespan): {pname} ({pid}) lifespan at least {min_age} years "
                        f"({p.get('born')!r}–{p.get('died')!r}, > 105)"
                    )
            if p.get("living") and not p.get("died") and b and b.max_date:
                if (today_year - b.max_date.year) > 115:
                    warnings.append(
                        f"Biological warning (lifespan): {pname} ({pid}) marked living without death date "
                        f"at age > 115 (born {p.get('born')!r})"
                    )

        # Parent-child checks (posthumous birth + parent age at child's birth)
        for rel in p.get("parents") or ():
            if not isinstance(rel, dict):
                continue
            par_id = rel.get("id")
            if not isinstance(par_id, str) or par_id not in by_id:
                continue
            par = by_id[par_id]
            par_name = par.get("name") or par_id
            par_sex = par.get("sex")
            pd = parsed_died[par_id]
            pb = parsed_born[par_id]

            # 3. Posthumous check
            if b and b.min_date and pd and pd.max_date:
                if not (_is_bio_allowed(pid, "posthumous", by_id, rules) or _is_bio_allowed(par_id, "posthumous", by_id, rules)):
                    if par_sex == "f":
                        if b.min_date > pd.max_date:
                            errors.append(
                                f"Biological error (posthumous): {pname} ({pid}) born ({p.get('born')!r}) "
                                f"after mother {par_name} ({par_id}) died ({par.get('died')!r})"
                            )
                    else:
                        coarse = b.exact_level not in ("day", "month") or pd.exact_level not in ("day", "month")
                        is_posthumous_over_1y = (
                            (b.min_date.year > pd.max_date.year + 1)
                            if coarse
                            else (b.min_date > _add_one_year(pd.max_date))
                        )
                        if is_posthumous_over_1y:
                            errors.append(
                                f"Biological error (posthumous): {pname} ({pid}) born ({p.get('born')!r}) "
                                f">1 year after father {par_name} ({par_id}) died ({par.get('died')!r})"
                            )

            # 4. Parent age at child's birth
            if pb and b:
                if not (_is_bio_allowed(pid, "parent_age", by_id, rules) or _is_bio_allowed(par_id, "parent_age", by_id, rules)):
                    if pb.min_date and b.max_date:
                        max_age = _int_age(pb.min_date, b.max_date)
                        if max_age < 14:
                            errors.append(
                                f"Biological error (parent_age): {par_name} ({par_id}) was at most age {max_age} "
                                f"(< 14) at birth of {pname} ({pid})"
                            )
                        elif max_age < 16:
                            warnings.append(
                                f"Biological warning (parent_age): {par_name} ({par_id}) was at most age {max_age} "
                                f"(< 16) at birth of {pname} ({pid})"
                            )
                    if pb.max_date and b.min_date:
                        min_age = _int_age(pb.max_date, b.min_date)
                        if par_sex == "f":
                            if min_age > 55:
                                errors.append(
                                    f"Biological error (parent_age): mother {par_name} ({par_id}) was at least age {min_age} "
                                    f"(> 55) at birth of {pname} ({pid})"
                                )
                            elif min_age > 50:
                                warnings.append(
                                    f"Biological warning (parent_age): mother {par_name} ({par_id}) was at least age {min_age} "
                                    f"(> 50) at birth of {pname} ({pid})"
                                )
                        elif par_sex == "m":
                            if min_age > 80:
                                warnings.append(
                                    f"Biological warning (parent_age): father {par_name} ({par_id}) was at least age {min_age} "
                                    f"(> 80) at birth of {pname} ({pid})"
                                )

        # 5. Marriage date checks
        spouses = [sp for sp in (p.get("spouses") or ()) if isinstance(sp, dict)]
        marriage_evs = [
            ev
            for ev in (p.get("ev") or ())
            if isinstance(ev, dict) and str(ev.get("type") or "").strip().lower() == "marriage"
        ]
        # Only infer a sole in-tree spouse for an unlabeled Marriage event when the person has
        # a single Marriage event; multiple Marriage events (e.g., a widow's remarriage to an
        # out-of-tree spouse) must not be blindly attributed to the first/sole in-tree spouse.
        sole_spouse_id = (
            spouses[0].get("id") if len(spouses) == 1 and len(marriage_evs) == 1 else None
        )
        marriage_records: list[tuple[str, str | None]] = []
        for ev in marriage_evs:
            raw_md = ev.get("date")
            if raw_md is not None and not _is_skippable_date_str(raw_md):
                sp_ref = ev.get("spouse_id") or ev.get("spouse") or sole_spouse_id
                marriage_records.append((raw_md, sp_ref if isinstance(sp_ref, str) else None))
        for sp in spouses:
            raw_md = sp.get("date") or sp.get("married")
            if raw_md is not None and not _is_skippable_date_str(raw_md):
                sp_ref = sp.get("id")
                marriage_records.append((raw_md, sp_ref if isinstance(sp_ref, str) else None))

        for raw_md, sp_id in marriage_records:
            md = parse_genealogy_date(raw_md) if isinstance(raw_md, str) else None
            if md is None:
                warnings.append(f"Invalid or unparseable marriage date for {pname} ({pid}): {raw_md!r}")
                continue
            targets: list[tuple[str, dict, ParsedDate | None, ParsedDate | None]] = [(pid, p, b, d)]
            if sp_id and sp_id in by_id and sp_id != pid:
                targets.append((sp_id, by_id[sp_id], parsed_born[sp_id], parsed_died[sp_id]))

            if _is_bio_allowed(pid, "marriage_date", by_id, rules) or (
                sp_id and _is_bio_allowed(sp_id, "marriage_date", by_id, rules)
            ):
                continue

            for tid, tp, tb, td in targets:
                tname = tp.get("name") or tid
                if tb and tb.min_date and md.max_date and md.max_date < tb.min_date:
                    errors.append(
                        f"Chronological error (marriage_date): {tname} ({tid}) marriage ({raw_md!r}) "
                        f"earlier than birth ({tp.get('born')!r})"
                    )
                elif tb and tb.min_date and md.max_date and _int_age(tb.min_date, md.max_date) < 14:
                    warnings.append(
                        f"Chronological warning (marriage_date): {tname} ({tid}) marriage ({raw_md!r}) "
                        f"under age 14 (born {tp.get('born')!r})"
                    )
                if td and td.max_date and md.min_date and md.min_date > td.max_date:
                    errors.append(
                        f"Chronological error (marriage_date): {tname} ({tid}) marriage ({raw_md!r}) "
                        f"after death ({tp.get('died')!r})"
                    )

    # 6. Cycle detection & pedigree-collapse reporting
    _detect_cycles_and_pedigree_collapse(people, by_id, site, rules, errors, infos)

    return (
        list(dict.fromkeys(errors)),
        list(dict.fromkeys(warnings)),
        list(dict.fromkeys(infos)),
    )
