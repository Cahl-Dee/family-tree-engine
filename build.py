#!/usr/bin/env python3
"""Source of truth: people.json + sources.json (+ optional site.json / site_rules.json).
Usage: python3 build.py [--data DIR] [--out DIR]
Validates references & privacy rules and regenerates TREE.md, PEOPLE.md and index.html."""
import argparse
import html
import json
import pathlib
import re
import sys

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from migrations import validate_person_migrations
from privacy_rules import (
    CONFIDENCE_VALUES,
    MONTH_RE,
    check_living_pii_text,
    is_child_person as _is_child,
    is_living_privacy,
    is_private_site_source,
    load_site_and_rules,
    validate_living_career_place,
)

DEFAULT_GEN_NAMES = {
    0: "Next generation",
    1: "Current generation",
    2: "Parents, aunts and uncles",
    3: "Grandparents",
    4: "Great-grandparents",
    5: "2x great-grandparents",
    6: "3x great-grandparents",
    7: "4x great-grandparents",
    8: "5x great-grandparents",
}


def main():
    parser = argparse.ArgumentParser(description="Validate family-tree data and generate TREE.md, PEOPLE.md, and index.html.")
    parser.add_argument("--data", default=".", help="Directory containing people.json, sources.json, and optional site.json")
    parser.add_argument("--out", default=None, help="Output directory (defaults to --data)")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data).resolve()
    out_dir = pathlib.Path(args.out).resolve() if args.out else data_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    site, rules = load_site_and_rules(data_dir)
    title = site.get("title") or "Family Tree"
    names = dict(DEFAULT_GEN_NAMES)
    for k, v in (site.get("generation_labels") or {}).items():
        try:
            names[int(k)] = v
        except (TypeError, ValueError):
            pass

    P = json.loads((data_dir / "people.json").read_text(encoding="utf-8"))
    S = json.loads((data_dir / "sources.json").read_text(encoding="utf-8"))
    by = {p["id"]: p for p in P}
    ids = by

    private_src_cache: dict[str, bool] = {}

    def _is_private_src(src_id: str) -> bool:
        cached = private_src_cache.get(src_id)
        if cached is not None:
            return cached
        sdata = S[src_id]
        res = (
            is_private_site_source(src_id, sdata.get("title", ""), rules)
            or "private_archive" in (sdata.get("url", "") + sdata.get("local_file", "")).lower()
        )
        private_src_cache[src_id] = res
        return res

    exists_cache: dict[str, bool] = {}

    def _local_exists(rel_path: str) -> bool:
        cached = exists_cache.get(rel_path)
        if cached is not None:
            return cached
        res = (data_dir / rel_path).exists()
        exists_cache[rel_path] = res
        return res

    YEAR4_RE = re.compile(r"\d{4}")
    SAFE_URL_RE = re.compile(r"^(?:https?://|documents/|ancestry/media/)")
    MD_LINK = re.compile(r"\[([^\]]+)\]\(((?:https?://|documents/|ancestry/media/)(?:[^\s()]+|\([^\s()]*\))+)\)")
    MON_NUM = {
        "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
        "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
        "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
        "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    }
    BOUNDED_RE = re.compile(r"^(?:before|after|between|from)\b", re.I)
    RANGE_RE = re.compile(r"\d{4}\s*[-–]\s*\d{4}")
    APPROX_RE = re.compile(r"^(?:c\.|c\d|about|abt\.?|circa)\b|\bbapti[sz]", re.I)
    DMY_RE = re.compile(r"\b(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{3,4})\b")
    MDY_RE = re.compile(r"\b([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{3,4})\b")
    MY_RE = re.compile(r"\b([A-Za-z]+)\.?\s+(\d{3,4})\b")
    Y_RE = re.compile(r"\b(\d{3,4})\b")

    def _parse_date(s: str):
        raw = (s or "").strip()
        if not raw or BOUNDED_RE.match(raw) or RANGE_RE.search(raw):
            return None
        q = bool(APPROX_RE.search(raw))
        m = DMY_RE.search(raw)
        if m and m.group(2).lower() in MON_NUM:
            return (int(m.group(3)), MON_NUM[m.group(2).lower()], int(m.group(1)), q)
        m = MDY_RE.search(raw)
        if m and m.group(1).lower() in MON_NUM:
            return (int(m.group(3)), MON_NUM[m.group(1).lower()], int(m.group(2)), q)
        m = MY_RE.search(raw)
        if m and m.group(1).lower() in MON_NUM:
            return (int(m.group(2)), MON_NUM[m.group(1).lower()], None, q)
        m = Y_RE.search(raw)
        return (int(m.group(1)), None, None, q) if m else None

    def age_at_death(born: str, died: str) -> str:
        b = _parse_date(born)
        d = _parse_date(died)
        if not b or not d:
            return ""
        y = d[0] - b[0]
        if b[1] and d[1] and (d[1] < b[1] or (d[1] == b[1] and b[2] and d[2] and d[2] < b[2])):
            y -= 1
        if y < 0 or y > 115:
            return ""
        if y == 0:
            return "age <1"
        exact = (not b[3]) and (not d[3]) and bool(b[1] and d[1] and (b[1] != d[1] or (b[2] and d[2])))
        return f"age {'' if exact else '~'}{y}"

    def safe_url(u: str) -> str:
        return u if (u and SAFE_URL_RE.match(u) and ".." not in u.split("/")) else ""

    bad = []
    is_child_by_id: dict[str, bool] = {}
    is_living_by_id: dict[str, bool] = {}
    years_by_id: dict[str, str] = {}
    by_gen: dict[int, list[dict]] = {}

    for p in P:
        pid = p["id"]
        by_gen.setdefault(p["gen"], []).append(p)
        for k in ("parents", "spouses"):
            for r in p.get(k, ()):
                if r["id"] not in ids:
                    bad.append(f'{pid}: unknown {k} {r["id"]}')
        p_sources = p.get("sources")
        if not p_sources:
            bad.append(f"{pid}: no source")
        else:
            for s in p_sources:
                if s not in S:
                    bad.append(f"{pid}: unknown source {s}")
        born = p.get("born", "")
        if p.get("living") and born and MONTH_RE.search(born):
            bad.append(f"{pid}: living exact month/day DOB ({born!r})")
        if p.get("under13"):
            for forb in ("born", "birthplace", "died", "buried", "careers", "education", "news", "migrations"):
                if p.get(forb):
                    bad.append(f"{pid}: under13 has forbidden field {forb}")
        ch = _is_child(p)
        is_child_by_id[pid] = ch
        careers = p.get("careers")
        education = p.get("education")
        news = p.get("news")
        if ch and (careers or education or news):
            bad.append(f"{pid}: child/under13 cannot have careers, education, or news")
        lv = is_living_privacy(p, rules)
        is_living_by_id[pid] = lv
        bad.extend(validate_person_migrations(p, S, rules))
        if careers:
            for idx, c in enumerate(careers):
                if not isinstance(c, dict) or not str(c.get("role") or "").strip():
                    bad.append(f"{pid}.careers[{idx}]: missing role")
                    continue
                if c.get("confidence") not in CONFIDENCE_VALUES:
                    bad.append(f'{pid}.careers[{idx}]: invalid confidence {c.get("confidence")!r}')
                src = c.get("source")
                if not src or src not in S:
                    bad.append(f"{pid}.careers[{idx}]: missing or unknown source {src!r}")
                elif _is_private_src(src):
                    bad.append(f"{pid}.careers[{idx}]: private source {src!r} forbidden")
                if lv:
                    pl = (c.get("place") or "").strip()
                    if pl and not validate_living_career_place(pl, rules):
                        bad.append(f"{pid}.careers[{idx}]: living place {pl!r} must be State/Region, Country or Country")
                    for fld in ("role", "org", "place", "summary"):
                        val = c.get(fld)
                        if val:
                            bad.extend(check_living_pii_text(str(val), f"{pid}.careers[{idx}].{fld}", rules))
        if education:
            for idx, ed in enumerate(education):
                if not isinstance(ed, dict) or not str(ed.get("school") or "").strip():
                    bad.append(f"{pid}.education[{idx}]: missing school")
                    continue
                if ed.get("confidence") not in CONFIDENCE_VALUES:
                    bad.append(f'{pid}.education[{idx}]: invalid confidence {ed.get("confidence")!r}')
                src = ed.get("source")
                if not src or src not in S:
                    bad.append(f"{pid}.education[{idx}]: missing or unknown source {src!r}")
                elif _is_private_src(src):
                    bad.append(f"{pid}.education[{idx}]: private source {src!r} forbidden")
                if lv:
                    pl = (ed.get("place") or "").strip()
                    if pl and not validate_living_career_place(pl, rules):
                        bad.append(f"{pid}.education[{idx}]: living place {pl!r} must be State/Region, Country or Country")
                    for fld in ("school", "program", "place", "summary"):
                        val = ed.get(fld)
                        if val:
                            bad.extend(check_living_pii_text(str(val), f"{pid}.education[{idx}].{fld}", rules))
        if news:
            for idx, nw in enumerate(news):
                if not isinstance(nw, dict) or not str(nw.get("title") or "").strip():
                    bad.append(f"{pid}.news[{idx}]: missing title")
                    continue
                if nw.get("confidence") not in CONFIDENCE_VALUES:
                    bad.append(f'{pid}.news[{idx}]: invalid confidence {nw.get("confidence")!r}')
                src = nw.get("source")
                if not src or src not in S:
                    bad.append(f"{pid}.news[{idx}]: missing or unknown source {src!r}")
                elif _is_private_src(src):
                    bad.append(f"{pid}.news[{idx}]: private source {src!r} forbidden")
                nu = (nw.get("url") or "").strip()
                if nu:
                    if "private_archive" in nu.lower() or not nu.startswith(("http://", "https://", "documents/", "ancestry/media/")):
                        bad.append(f"{pid}.news[{idx}]: invalid url {nu!r}")
                    elif nu.startswith(("documents/", "ancestry/media/")) and not _local_exists(nu):
                        bad.append(f"{pid}.news[{idx}]: missing local file {nu!r}")
                if lv:
                    for fld in ("title", "publication", "summary"):
                        val = nw.get(fld)
                        if val:
                            bad.extend(check_living_pii_text(str(val), f"{pid}.news[{idx}].{fld}", rules))
        died = p.get("died", "")
        if died:
            byr = YEAR4_RE.findall(born) if born else None
            dyr = YEAR4_RE.findall(died)
            years_by_id[pid] = f" ({byr[-1] if byr else '?'}-{dyr[-1] if dyr else '?'})"
        else:
            years_by_id[pid] = ""

    if len(by) != len(P):
        bad.append("duplicate ids")
    if bad:
        sys.exit("\n".join(bad))

    # Mermaid tree
    m = ["# Tree", "", "Solid line: confirmed. Dotted line: probable or unproven.", "", "```mermaid", "flowchart TD"]
    m_append = m.append
    for p in P:
        pid = p["id"]
        m_append(f'  {pid}["{p["name"].replace(chr(34), chr(39))}{years_by_id[pid]}"]')
    for p in P:
        pid = p["id"]
        for r in p.get("parents", ()):
            st = r["status"]
            m_append(f'  {r["id"]} {"-->" if st == "confirmed" else "-.->|" + st + "|"} {pid}')
        for r in p.get("spouses", ()):
            m_append(f'  {pid} {"---" if r["status"] == "confirmed" else "-.-"} {r["id"]}')
    m_append("```")
    (out_dir / "TREE.md").write_text("\n".join(m) + "\n", encoding="utf-8")

    md_link_cache: dict[str, str] = {}

    def link(s: str) -> str:
        cached = md_link_cache.get(s)
        if cached is not None:
            return cached
        x = S[s]
        lf = safe_url(x.get("local_file", ""))
        u = safe_url(x.get("url", ""))
        if lf:
            out = f'[{x["title"]}]({lf})'
            if u and u != lf:
                out += f" ([Original archive]({u}))"
        else:
            out = f'[{x["title"]}]({u})' if u else x["title"]
        md_link_cache[s] = out
        return out

    def _merged_notes(p: dict) -> list[str]:
        notes = p.get("notes") or ()
        pub = p.get("public_notes")
        if not pub:
            return notes
        seen = set(notes)
        return list(notes) + [n for n in pub if n not in seen]

    sorted_gens = sorted(by_gen)

    o = ["# People", ""]
    o_append = o.append
    for g in sorted_gens:
        o.extend((f"## Generation {g}", ""))
        for p in by_gen[g]:
            pid = p["id"]
            o_append(f'### {p["name"]}{years_by_id[pid]}')
            for k, l in (("born", "Born"), ("birthplace", "Birthplace"), ("died", "Died"), ("buried", "Buried")):
                val = p.get(k)
                if val:
                    if k == "died":
                        ag = age_at_death(p.get("born", ""), val)
                        if ag:
                            val = f"{val} ({ag})"
                    o_append(f"- {l}: {val}")
            for k, l in (("parents", "Parent"), ("spouses", "Spouse")):
                for r in p.get(k, ()):
                    tag = " (divorced)" if r.get("divorced") else (" (partner)" if r.get("partner") else "")
                    o_append(f'- {l}: {by[r["id"]]["name"]}{tag} [{r["status"]}]')
            other_names = p.get("other_names")
            if other_names:
                o_append("- Also recorded as: " + "; ".join(f'{x["name"]} ({x["where"]})' for x in other_names))
            migrations = p.get("migrations")
            if migrations and not is_living_by_id[pid]:
                def _fmt_mig_md(x):
                    st = x.get("status")
                    tag = f" [{st}]" if st and st != "confirmed" else ""
                    ba = f" ({x['basis']})" if x.get("basis") else ""
                    dt = f'{x["date"]}: ' if x.get("date") else ""
                    return f'{dt}{x.get("from","")} → {x.get("to","")}{tag}{ba}'
                o_append("- Migrations: " + "; ".join(_fmt_mig_md(x) for x in migrations))
            if not is_child_by_id[pid]:
                careers = p.get("careers")
                if careers:
                    for c in careers:
                        desc = " — ".join(filter(None, (c.get("role"), c.get("org"), c.get("years"), c.get("place"))))
                        conf = f' [{c["confidence"]}]' if c.get("confidence") else ""
                        csrc = c.get("source")
                        src = f" (Source: {link(csrc)})" if csrc in S else ""
                        summ = f' — {c["summary"]}' if c.get("summary") else ""
                        o_append(f"- Career: {desc}{conf}{summ}{src}")
                education = p.get("education")
                if education:
                    for ed in education:
                        desc = " — ".join(filter(None, (ed.get("school"), ed.get("program"), ed.get("years"), ed.get("place"))))
                        conf = f' [{ed["confidence"]}]' if ed.get("confidence") else ""
                        esrc = ed.get("source")
                        src = f" (Source: {link(esrc)})" if esrc in S else ""
                        summ = f' — {ed["summary"]}' if ed.get("summary") else ""
                        o_append(f"- Education: {desc}{conf}{summ}{src}")
                news = p.get("news")
                if news:
                    for nw in news:
                        nsrc = nw.get("source", "")
                        u = nw.get("url") or (S.get(nsrc, {}).get("url", ""))
                        lbl = f'[{nw["title"]}]({u})' if u else nw["title"]
                        meta = ", ".join(filter(None, (nw.get("publication"), nw.get("date"))))
                        conf = f' [{nw["confidence"]}]' if nw.get("confidence") else ""
                        src = f" (Source: {link(nsrc)})" if nsrc in S else ""
                        o_append(
                            f"- In the News: {lbl}"
                            + (f" ({meta})" if meta else "")
                            + conf
                            + (f' — {nw["summary"]}' if nw.get("summary") else "")
                            + src
                        )
            for n in _merged_notes(p):
                o_append(f"- {n}")
            o_append("- Sources: " + "; ".join(link(s) for s in p["sources"]))
            o_append("")
    (out_dir / "PEOPLE.md").write_text("\n".join(o), encoding="utf-8")

    # Fallback HTML
    e = html.escape

    def render_note(s: str) -> str:
        if not s:
            return ""
        if "](" not in s:
            return e(s)
        out, last = [], 0
        for match in MD_LINK.finditer(s):
            out.append(e(s[last:match.start()]))
            out.append(f'<a href="{e(match.group(2))}" target="_blank" rel="noopener noreferrer">{e(match.group(1))}</a>')
            last = match.end()
        out.append(e(s[last:]))
        return "".join(out)

    html_src_div_cache: dict[str, str] = {}

    def html_source_div(s: str) -> str:
        cached = html_src_div_cache.get(s)
        if cached is not None:
            return cached
        x = S[s]
        xlf = safe_url(x.get("local_file", ""))
        xu = safe_url(x.get("url", ""))
        if xlf:
            orig = f' (<a href="{e(xu)}" target="_blank" rel="noopener noreferrer">Original archive &#8599;</a>)' if (xu and xu != xlf) else ""
            res = f'<div class=s><a href="{e(xlf)}" target="_blank" rel="noopener noreferrer">{e(x["title"])}</a>{orig}</div>'
        elif xu:
            res = f'<div class=s><a href="{e(xu)}" target="_blank" rel="noopener noreferrer">{e(x["title"])}</a></div>'
        else:
            res = f'<div class=s>{e(x["title"])}</div>'
        html_src_div_cache[s] = res
        return res

    h = [
        f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title>',
        '<style>:root{color-scheme:light dark}body{font:15px/1.45 system-ui;margin:0;padding:20px}h1{margin:0 0 4px}.g{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 6px}h2{font-size:14px;opacity:.6;margin:22px 0 8px}details{border:1px solid #8886;border-radius:10px;padding:8px 12px;max-width:340px;transition:border-color .18s ease,box-shadow .18s ease,transform .18s ease}details:hover{border-color:#c608}details[open]{border-color:#c60;box-shadow:0 4px 14px #00000014}details[open]>:not(summary){animation:fi .2s ease}summary{cursor:pointer}.s{font-size:12px;opacity:.7}@keyframes fi{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}</style>',
        f'<h1>{e(title)}</h1><div class="s">Tap a person. Each link says confirmed, probable or unproven.</div>',
    ]
    h_append = h.append
    for g in sorted_gens:
        h_append(f'<h2>{g}. {e(names.get(g, ""))}</h2><div class="g">')
        for p in by_gen[g]:
            pid = p["id"]
            h_append(f'<details><summary>{e(p["name"] + years_by_id[pid])}</summary>')
            # Same rule as the explorer: living people keep names and relationships only in this page.
            reduced = is_child_by_id[pid] or is_living_by_id[pid]
            if not reduced:
                for k in ("born", "birthplace", "died", "buried"):
                    val = p.get(k)
                    if val:
                        if k == "died":
                            ag = age_at_death(p.get("born", ""), val)
                            if ag:
                                val = f"{val} ({ag})"
                        h_append(f"<div>{k}: {e(val)}</div>")
            for k in ("parents", "spouses"):
                label_k = k[:-1]
                for r in p.get(k, ()):
                    tag = " (divorced)" if r.get("divorced") else (" (partner)" if r.get("partner") else "")
                    h_append(f'<div>{label_k}: {e(by[r["id"]]["name"])}{tag} ({r["status"]})</div>')
            if reduced:
                h_append("</details>")
                continue
            other_names = p.get("other_names")
            if other_names:
                h_append('<div class=s>Also recorded as: ' + "; ".join(f'{e(x["name"])} ({e(x["where"])})' for x in other_names) + "</div>")
            migrations = p.get("migrations")
            if migrations and not is_living_by_id[pid]:
                def _fmt_mig_html(x):
                    st = x.get("status")
                    tag = f' [{e(st)}]' if st and st != "confirmed" else ""
                    dt = f'{e(x["date"])}: ' if x.get("date") else ""
                    ba = f' ({e(x["basis"])})' if x.get("basis") else ""
                    return f'{dt}{e(x.get("from",""))} &rarr; {e(x.get("to",""))}{tag}{ba}'
                h_append('<div class=s>Migrations: ' + "; ".join(_fmt_mig_html(x) for x in migrations) + "</div>")
            careers = p.get("careers")
            if careers:
                for c in careers:
                    desc = e(" — ".join(filter(None, (c.get("role"), c.get("org"), c.get("years"), c.get("place")))))
                    conf = f' [{e(c["confidence"])}]' if c.get("confidence") else ""
                    cs = S.get(c.get("source", ""))
                    src = ""
                    if cs:
                        cu = safe_url(cs.get("url", ""))
                        src = f' (Source: <a href="{e(cu)}" target="_blank" rel="noopener noreferrer">{e(cs["title"])}</a>)' if cu else f' (Source: {e(cs["title"])})'
                    h_append(f'<div class=s>Career: {desc}{conf}{src}</div>')
            education = p.get("education")
            if education:
                for ed in education:
                    desc = e(" — ".join(filter(None, (ed.get("school"), ed.get("program"), ed.get("years"), ed.get("place")))))
                    conf = f' [{e(ed["confidence"])}]' if ed.get("confidence") else ""
                    es = S.get(ed.get("source", ""))
                    src = ""
                    if es:
                        eu = safe_url(es.get("url", ""))
                        src = f' (Source: <a href="{e(eu)}" target="_blank" rel="noopener noreferrer">{e(es["title"])}</a>)' if eu else f' (Source: {e(es["title"])})'
                    h_append(f'<div class=s>Education: {desc}{conf}{src}</div>')
            news = p.get("news")
            if news:
                for nw in news:
                    nsrc = nw.get("source", "")
                    ns = S.get(nsrc)
                    u = safe_url(nw.get("url") or (ns.get("url", "") if ns else ""))
                    meta = ", ".join(filter(None, (nw.get("publication"), nw.get("date"))))
                    ttl = f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer">{e(nw["title"])}</a>' if u else e(nw["title"])
                    conf = f' [{e(nw["confidence"])}]' if nw.get("confidence") else ""
                    src = f' (Source: {e(ns["title"])})' if ns else ""
                    h_append(f'<div class=s>News: {ttl}' + (f' ({e(meta)})' if meta else '') + conf + src + '</div>')
            for n in _merged_notes(p):
                h_append(f"<div class=s>{render_note(n)}</div>")
            for s in p["sources"]:
                h_append(html_source_div(s))
            h_append("</details>")
        h_append("</div>")
    (out_dir / "index.html").write_text("\n".join(h), encoding="utf-8")
    print(len(P), "people,", len(S), "sources OK")


if __name__ == "__main__":
    main()
