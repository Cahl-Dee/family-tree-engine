#!/usr/bin/env python3
"""Load-bearing bottleneck auditor for family-tree-engine (Issue #139).

Ranks unproven, probable, speculative, or thinly-evidenced parent links by
how many unique upstream ancestors depend exclusively (or primarily) on that
single edge under cycle-safe DAG traversal with pedigree-collapse awareness.
"""
from __future__ import annotations

from collections import deque
import functools
import re
from typing import Any
import unicodedata

_SPLIT_PARENS_RE = re.compile(r"\([^)]*\)|\"[^\"]*\"")
_SUFFIX_TOKENS = frozenset({"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"})
_BURIAL_ONLY_RE = re.compile(r"\b(burials?/deathplaces?|missing deathplace|find a grave)\b", re.I)
_BLOCKED_STATUS_RE = re.compile(r"^(?:catalog_gap|blocked|offline|locked|paywall|unfilmed)\b", re.I)
_BLOCKED_TEXT_RE = re.compile(
    r"\b(?:catalog[_ ]gap|unfilmed|not filmed|not digitized|filming gap|"
    r"offline[- ]only|offline\b|blocked\b|in[- ]person|diocesan archive|archivo diocesano|"
    r"comune\b|pec\b|courthouse|parish office|paywall|locked\b|"
    r"registro civil[^.;]{0,40}offline)\b",
    re.I,
)
_STATUS_RISK = {"speculative": 3, "unproven": 3, "probable": 2}


_FOLD_EXTRA_BN = str.maketrans({
    "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ø": "o", "Ø": "o",
    "\u02bb": "", "\u02bc": "",
})


@functools.lru_cache(maxsize=4096)
def _fold(text: str | None) -> str:
    if not text:
        return ""
    s = str(text)
    if not s.isascii():
        s = s.casefold().translate(_FOLD_EXTRA_BN)
        s = "".join(
            c for c in unicodedata.normalize("NFKD", s)
            if not (
                (0x0300 <= ord(c) <= 0x036F)
                or (0x0591 <= ord(c) <= 0x05C7)
                or (0x064B <= ord(c) <= 0x065F)
                or ord(c) == 0x0670
            )
        )
        s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def _surname_slug(name: str | None) -> str:
    clean = _SPLIT_PARENS_RE.sub(" ", name or "").strip()
    parts = [w for w in clean.split() if w and w.lower() not in _SUFFIX_TOKENS]
    if not parts:
        return "other"
    slug = re.sub(r"[^a-z0-9]+", "", _fold(parts[-1]))
    return slug or "other"


def _compute_lineages(
    people: list[dict],
    by_id: dict[str, dict],
    site: dict | None,
    rules: dict | None,
) -> dict[str, str]:
    """Assign branch lineages using rules['lineage_seeds'] when present, else surname fallback."""
    lineage: dict[str, str] = {}
    idx_of = {p["id"]: i for i, p in enumerate(people) if isinstance(p, dict) and "id" in p}
    seeds = [tuple(x) for x in ((rules or {}).get("lineage_seeds") or [])]

    for root_id, tag in seeds:
        if root_id not in by_id:
            continue
        q = [root_id]
        while q:
            cur = q.pop()
            if cur in lineage:
                continue
            lineage[cur] = tag
            for r in by_id[cur].get("parents") or ():
                pid = r["id"] if isinstance(r, dict) else r
                if pid in by_id and pid not in lineage:
                    q.append(pid)

    if lineage:
        neighbors_of: dict[str, list[str]] = {}
        for p in people:
            if not isinstance(p, dict) or "id" not in p:
                continue
            pid = p["id"]
            for r in p.get("parents") or ():
                rid = r["id"] if isinstance(r, dict) else r
                neighbors_of.setdefault(rid, []).append(pid)
            for sid in p.get("siblings") or ():
                neighbors_of.setdefault(sid, []).append(pid)
            for r in p.get("spouses") or ():
                rid = r["id"] if isinstance(r, dict) else r
                neighbors_of.setdefault(rid, []).append(pid)

        candidates: set[str] = set()
        for assigned_id in lineage:
            for nb in neighbors_of.get(assigned_id, ()):
                if nb not in lineage:
                    candidates.add(nb)

        while candidates:
            ordered = sorted(candidates, key=lambda x: idx_of.get(x, 0))
            candidates.clear()
            for pid in ordered:
                if pid in lineage or pid not in by_id:
                    continue
                p = by_id[pid]
                tag = None
                for r in p.get("parents") or ():
                    rid = r["id"] if isinstance(r, dict) else r
                    if rid in lineage:
                        tag = lineage[rid]
                        break
                if tag is None:
                    for sid in p.get("siblings") or ():
                        if sid in lineage:
                            tag = lineage[sid]
                            break
                if tag is None:
                    for r in p.get("spouses") or ():
                        rid = r["id"] if isinstance(r, dict) else r
                        if rid in lineage:
                            tag = lineage[rid]
                            break
                if tag is not None:
                    lineage[pid] = tag
                    for nb in neighbors_of.get(pid, ()):
                        if nb not in lineage:
                            candidates.add(nb)

    return lineage


def _effective_sources(p: dict, sources: dict[str, dict] | None) -> list[str]:
    out: list[str] = []
    for sid in p.get("sources") or ():
        sid_s = str(sid)
        if sid_s.startswith("fs_"):
            continue
        if sources is not None:
            sdata = sources.get(sid_s)
            if isinstance(sdata, dict):
                title_low = str(sdata.get("title") or "").lower()
                if "public tree" in title_low:
                    continue
        out.append(sid_s)
    return out


def _local_scan_count(p: dict, sources: dict[str, dict] | None) -> int:
    if sources is None:
        return 0
    cnt = 0
    for sid in p.get("sources") or ():
        sdata = sources.get(str(sid))
        if not isinstance(sdata, dict):
            continue
        lf = str(sdata.get("local_file") or "").strip()
        url = str(sdata.get("url") or "").strip()
        if lf or url.startswith(("documents/", "ancestry/")):
            cnt += 1
    return cnt


def _person_match_patterns(pid: str, name: str) -> list[re.Pattern[str]]:
    pats: list[re.Pattern[str]] = []
    pid_f = _fold(pid)
    if pid_f:
        pats.append(re.compile(rf"(?<![a-z0-9_]){re.escape(pid_f)}(?![a-z0-9_])"))
    clean = _fold(_SPLIT_PARENS_RE.sub(" ", name or ""))
    no_parens = _fold(re.sub(r"[()]", " ", name or ""))
    seen = {pid_f}
    for nm in (clean, no_parens):
        if nm and len(nm) >= 3 and nm not in seen:
            seen.add(nm)
            pats.append(re.compile(rf"(?<![a-z0-9]){re.escape(nm)}(?![a-z0-9])"))
    return pats


def _matches_any(folded_text: str, pats: list[re.Pattern[str]]) -> bool:
    return bool(folded_text) and any(p.search(folded_text) for p in pats)


def _index_ledger(ledger: dict | None) -> list[dict[str, Any]]:
    if not isinstance(ledger, dict):
        return []
    entries: list[dict[str, Any]] = []
    for raw in ledger.get("exhausted_searches") or ():
        if not isinstance(raw, dict):
            continue
        target = str(raw.get("target") or "")
        ft = _fold(target)
        if not ft or _BURIAL_ONLY_RE.search(ft):
            continue
        st_low = str(raw.get("status") or "").lower()
        blob = f"{raw.get('archive') or ''} {raw.get('result') or ''} {raw.get('gap_or_next') or ''}"
        is_blk = bool(_BLOCKED_STATUS_RE.search(st_low) or _BLOCKED_TEXT_RE.search(blob))
        entries.append({
            "target_fold": ft,
            "blocked": is_blk,
            "gap_or_next": str(raw.get("gap_or_next") or "").strip(),
        })
    for raw in ledger.get("negative_archives") or ():
        if not isinstance(raw, dict):
            continue
        st_low = str(raw.get("status") or "").lower()
        if st_low and not (st_low.startswith("exhausted") or _BLOCKED_STATUS_RE.search(st_low)):
            continue
        target = str(raw.get("target") or "")
        ft = _fold(target)
        if not ft or _BURIAL_ONLY_RE.search(ft):
            continue
        blob = f"{raw.get('archive') or ''} {raw.get('gap_or_next') or ''}"
        is_blk = bool(_BLOCKED_STATUS_RE.search(st_low) or _BLOCKED_TEXT_RE.search(blob))
        entries.append({
            "target_fold": ft,
            "blocked": is_blk,
            "gap_or_next": str(raw.get("gap_or_next") or "").strip(),
        })
    return entries


def _clean_md_line(line: str) -> str:
    s = line.strip()
    s = re.sub(r"^#{1,6}\s+", "", s)
    s = re.sub(r"^(?:[-*+]|\d+\.)\s+", "", s)
    s = re.sub(r"^\[[ xX]\]\s+", "", s)
    s = s.replace("**", "").replace("__", "").strip()
    return s


def _index_open_questions(open_questions_text: str) -> list[tuple[bool, str, str]]:
    """Return list of (is_heading, clean_text, folded_text) from OPEN_QUESTIONS.md."""
    if not open_questions_text:
        return []
    out: list[tuple[bool, str, str]] = []
    for raw in open_questions_text.splitlines():
        s = raw.strip()
        if not s or set(s) <= {"-", "=", "_"}:
            continue
        is_hd = s.startswith("#")
        clean = _clean_md_line(s)
        if not clean:
            continue
        out.append((is_hd, clean, _fold(clean)))
    return out


def _resolve_ledger_and_question(
    child_id: str,
    child_name: str,
    parent_id: str,
    parent_name: str,
    status: str,
    ledger_entries: list[dict[str, Any]],
    oq_lines: list[tuple[bool, str, str]],
    pat_cache: dict[str, list[re.Pattern[str]]],
) -> tuple[str, str]:
    def pats_for(pid: str, name: str) -> list[re.Pattern[str]]:
        p = pat_cache.get(pid)
        if p is None:
            p = _person_match_patterns(pid, name)
            pat_cache[pid] = p
        return p

    p_pats = pats_for(parent_id, parent_name)
    c_pats = pats_for(child_id, child_name)

    # Match ledger entries: prefer parent matches; fall back to child matches
    p_hits = [e for e in ledger_entries if _matches_any(e["target_fold"], p_pats)]
    l_hits = p_hits if p_hits else [e for e in ledger_entries if _matches_any(e["target_fold"], c_pats)]
    if any(e["blocked"] for e in l_hits):
        ledger_status = "blocked"
    elif l_hits:
        ledger_status = "exhausted"
    else:
        ledger_status = "open"

    ledger_gap = ""
    for e in reversed(l_hits):
        if e["gap_or_next"]:
            ledger_gap = e["gap_or_next"]
            break

    # Match OPEN_QUESTIONS.md: non-heading bullet/question lines first, then headings; parent before child
    oq_match = ""
    for is_hd_target in (False, True):
        for pats in (p_pats, c_pats):
            for is_hd, clean, folded in oq_lines:
                if is_hd == is_hd_target and _matches_any(folded, pats):
                    oq_match = clean
                    break
            if oq_match:
                break
        if oq_match:
            break

    next_question = oq_match or ledger_gap or f"Verify parent link {child_name} -> {parent_name} [{status}]"
    return ledger_status, next_question


def analyze_bottlenecks(
    people: list[dict],
    sources: dict[str, dict] | None = None,
    site: dict | None = None,
    rules: dict | None = None,
    ledger: dict | None = None,
    open_questions_text: str = "",
    *,
    roots: list[str] | None = None,
    include_thin: bool = False,
    thin_max_sources: int | None = None,
    status_filter: str | None = None,
    lineage_filter: str | None = None,
    gen_filter: int | None = None,
) -> dict[str, Any]:
    """Audit parent links reachable from roots and rank load-bearing bottlenecks."""
    by_id: dict[str, dict] = {
        p["id"]: p for p in people if isinstance(p, dict) and p.get("id")
    }

    if roots:
        raw_roots = list(roots)
    else:
        raw_roots = list(
            (rules or {}).get("direct_roots")
            or (site or {}).get("root_ids")
            or ([people[0]["id"]] if people and isinstance(people[0], dict) and people[0].get("id") else [])
        )

    resolved_roots: list[str] = []
    seen_roots: set[str] = set()
    for r in raw_roots:
        if r in by_id and r not in seen_roots:
            resolved_roots.append(r)
            seen_roots.add(r)

    if not resolved_roots:
        return {
            "roots": [],
            "reachable_ancestors": 0,
            "total_edges_audited": 0,
            "bottlenecks": [],
        }

    parents_of: dict[str, list[tuple[str, str]]] = {}
    for pid, p in by_id.items():
        edges: list[tuple[str, str]] = []
        for rel in p.get("parents") or ():
            if isinstance(rel, dict):
                par_id = rel.get("id")
                st = str(rel.get("status") or "confirmed")
            else:
                par_id = rel
                st = "confirmed"
            if par_id and par_id in by_id:
                edges.append((par_id, st))
        parents_of[pid] = edges

    # Multi-source cycle-safe BFS from resolved_roots
    dist: dict[str, int] = {}
    q: deque[str] = deque()
    for r in resolved_roots:
        dist[r] = 0
        q.append(r)

    while q:
        u = q.popleft()
        du = dist[u]
        for v, _st in parents_of.get(u, ()):
            if v not in dist:
                dist[v] = du + 1
                q.append(v)

    u_nodes = set(dist.keys())
    direct_ancestors = {v for u in u_nodes for v, _ in parents_of.get(u, ())}

    lineages = _compute_lineages(people, by_id, site, rules)
    ledger_entries = _index_ledger(ledger)
    oq_lines = _index_open_questions(open_questions_text)
    pat_cache: dict[str, list[re.Pattern[str]]] = {}
    upstream_cache: dict[str, set[str]] = {}

    def upstream_set(start_id: str) -> set[str]:
        cached = upstream_cache.get(start_id)
        if cached is not None:
            return cached
        vis = {start_id}
        uq: deque[str] = deque([start_id])
        while uq:
            cur = uq.popleft()
            for nxt, _st in parents_of.get(cur, ()):
                if nxt not in vis:
                    vis.add(nxt)
                    uq.append(nxt)
        upstream_cache[start_id] = vis
        return vis

    def reachable_without_edge(skip_child: str, skip_parent: str) -> set[str]:
        vis = set(resolved_roots)
        wq: deque[str] = deque(resolved_roots)
        while wq:
            cur = wq.popleft()
            for nxt, _st in parents_of.get(cur, ()):
                if cur == skip_child and nxt == skip_parent:
                    continue
                if nxt not in vis:
                    vis.add(nxt)
                    wq.append(nxt)
        return vis

    check_low_no_local = bool(include_thin or (thin_max_sources is not None and thin_max_sources >= 1))
    thin_threshold = thin_max_sources if (thin_max_sources is not None and thin_max_sources >= 1) else (1 if include_thin else 0)

    eff_cache: dict[str, list[str]] = {}
    local_cache: dict[str, int] = {}

    def eff_count(pid: str) -> int:
        c = eff_cache.get(pid)
        if c is None:
            c = _effective_sources(by_id[pid], sources)
            eff_cache[pid] = c
        return len(c)

    def local_count(pid: str) -> int:
        c = local_cache.get(pid)
        if c is None:
            c = _local_scan_count(by_id[pid], sources)
            local_cache[pid] = c
        return c

    status_filter_f = _fold(status_filter) if status_filter else None
    lineage_filter_f = _fold(lineage_filter) if lineage_filter else None

    total_edges_audited = 0
    seen_edges: set[tuple[str, str]] = set()
    bottlenecks: list[dict[str, Any]] = []

    for child_id in u_nodes:
        child = by_id[child_id]
        child_name = str(child.get("name") or child_id)
        child_gen = child.get("gen")
        min_depth = dist[child_id]
        child_explicit_lin = str(child.get("lineage") or "").strip().lower()

        for parent_id, status in parents_of.get(child_id, ()):
            if (child_id, parent_id) in seen_edges:
                continue
            seen_edges.add((child_id, parent_id))
            total_edges_audited += 1

            parent = by_id[parent_id]
            parent_name = str(parent.get("name") or parent_id)
            parent_gen = parent.get("gen")
            edge_lineage = (
                lineages.get(parent_id)
                or lineages.get(child_id)
                or child_explicit_lin
                or _surname_slug(child_name)
            )

            c_eff = eff_count(child_id)
            p_eff = eff_count(parent_id)
            c_loc = local_count(child_id)

            reasons: list[str] = []
            if status != "confirmed":
                reasons.append(f"status:{status}")

            thin_evidence = False
            if c_eff == 0 or p_eff == 0:
                thin_evidence = True
                reasons.append("thin_evidence:0_non_public_sources")
            elif check_low_no_local and c_eff <= thin_threshold and c_loc == 0:
                thin_evidence = True
                reasons.append(f"thin_evidence:{c_eff}_sources_0_local_scans")

            if status == "confirmed" and not thin_evidence:
                continue

            if status_filter_f and _fold(status) != status_filter_f:
                continue
            if lineage_filter_f and _fold(edge_lineage) != lineage_filter_f:
                continue
            if gen_filter is not None and child_gen != gen_filter:
                continue

            a_set = upstream_set(parent_id)
            u_without = reachable_without_edge(child_id, parent_id)
            exclusive_set = a_set - u_without
            exclusive_ancestors = len(exclusive_set)
            upstream_ancestors = len(a_set)
            shared_ancestors = upstream_ancestors - exclusive_ancestors

            ledger_status, next_question = _resolve_ledger_and_question(
                child_id,
                child_name,
                parent_id,
                parent_name,
                status,
                ledger_entries,
                oq_lines,
                pat_cache,
            )

            bottlenecks.append({
                "child_id": child_id,
                "child_name": child_name,
                "child_gen": child_gen,
                "parent_id": parent_id,
                "parent_name": parent_name,
                "parent_gen": parent_gen,
                "status": status,
                "min_depth": min_depth,
                "exclusive_ancestors": exclusive_ancestors,
                "exclusive_ids": sorted(exclusive_set),
                "upstream_ancestors": upstream_ancestors,
                "upstream_ids": sorted(a_set),
                "shared_ancestors": shared_ancestors,
                "thin_evidence": thin_evidence,
                "child_source_count": c_eff,
                "parent_source_count": p_eff,
                "reasons": reasons,
                "lineage": edge_lineage,
                "ledger_status": ledger_status,
                "next_question": next_question,
            })

    bottlenecks.sort(
        key=lambda b: (
            0 if b["status"] != "confirmed" else 1,
            -b["exclusive_ancestors"],
            -b["upstream_ancestors"],
            b["min_depth"],
            -_STATUS_RISK.get(b["status"], 1),
            b["child_id"],
            b["parent_id"],
        )
    )

    return {
        "roots": resolved_roots,
        "reachable_ancestors": len(direct_ancestors),
        "total_edges_audited": total_edges_audited,
        "bottlenecks": bottlenecks,
    }
