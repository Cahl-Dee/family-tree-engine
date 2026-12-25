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
    ids = {p["id"] for p in P}

    bad = []
    for p in P:
        pid = p["id"]
        for k in ("parents", "spouses"):
            bad += [f'{pid}: unknown {k} {r["id"]}' for r in p.get(k, []) if r["id"] not in ids]
        bad += [f'{pid}: unknown source {s}' for s in p.get("sources", []) if s not in S]
        if not p.get("sources"):
            bad.append(f"{pid}: no source")
        if p.get("living") and MONTH_RE.search(p.get("born", "")):
            bad.append(f'{pid}: living exact month/day DOB ({p.get("born")!r})')
        if p.get("under13"):
            for forb in ("born", "birthplace", "died", "buried", "careers", "news"):
                if p.get(forb):
                    bad.append(f"{pid}: under13 has forbidden field {forb}")
        if _is_child(p) and (p.get("careers") or p.get("news")):
            bad.append(f"{pid}: child/under13 cannot have careers or news")
        lv = is_living_privacy(p, rules)
        for idx, c in enumerate(p.get("careers", [])):
            if not isinstance(c, dict) or not str(c.get("role") or "").strip():
                bad.append(f"{pid}.careers[{idx}]: missing role")
                continue
            if c.get("confidence") not in CONFIDENCE_VALUES:
                bad.append(f'{pid}.careers[{idx}]: invalid confidence {c.get("confidence")!r}')
            src = c.get("source")
            if not src or src not in S:
                bad.append(f"{pid}.careers[{idx}]: missing or unknown source {src!r}")
            elif is_private_site_source(src, S[src].get("title", ""), rules) or "private_archive" in (S[src].get("url", "") + S[src].get("local_file", "")).lower():
                bad.append(f"{pid}.careers[{idx}]: private source {src!r} forbidden")
            if lv:
                pl = (c.get("place") or "").strip()
                if pl and not validate_living_career_place(pl, rules):
                    bad.append(f"{pid}.careers[{idx}]: living place {pl!r} must be State/Region, Country or Country")
                for fld in ("role", "org", "place", "summary"):
                    bad.extend(check_living_pii_text(str(c.get(fld) or ""), f"{pid}.careers[{idx}].{fld}", rules))
        for idx, nw in enumerate(p.get("news", [])):
            if not isinstance(nw, dict) or not str(nw.get("title") or "").strip():
                bad.append(f"{pid}.news[{idx}]: missing title")
                continue
            if nw.get("confidence") not in CONFIDENCE_VALUES:
                bad.append(f'{pid}.news[{idx}]: invalid confidence {nw.get("confidence")!r}')
            src = nw.get("source")
            if not src or src not in S:
                bad.append(f"{pid}.news[{idx}]: missing or unknown source {src!r}")
            elif is_private_site_source(src, S[src].get("title", ""), rules) or "private_archive" in (S[src].get("url", "") + S[src].get("local_file", "")).lower():
                bad.append(f"{pid}.news[{idx}]: private source {src!r} forbidden")
            nu = (nw.get("url") or "").strip()
            if nu:
                if "private_archive" in nu.lower() or not nu.startswith(("http://", "https://", "documents/", "ancestry/media/")):
                    bad.append(f"{pid}.news[{idx}]: invalid url {nu!r}")
                elif nu.startswith(("documents/", "ancestry/media/")) and not (data_dir / nu).exists():
                    bad.append(f"{pid}.news[{idx}]: missing local file {nu!r}")
            if lv:
                for fld in ("title", "publication", "summary"):
                    bad.extend(check_living_pii_text(str(nw.get(fld) or ""), f"{pid}.news[{idx}].{fld}", rules))
    if len(ids) != len(P):
        bad.append("duplicate ids")
    if bad:
        sys.exit("\n".join(bad))

    by = {p["id"]: p for p in P}

    def years(p):
        b, d = p.get("born", ""), p.get("died", "")
        if not d:
            return ""
        byr = re.findall(r"\d{4}", b)
        dyr = re.findall(r"\d{4}", d)
        bstr = byr[-1] if byr else "?"
        dstr = dyr[-1] if dyr else "?"
        return f" ({bstr}-{dstr})"

    # Mermaid tree
    m = ["# Tree", "", "Solid line: confirmed. Dotted line: probable or unproven.", "", "```mermaid", "flowchart TD"]
    for p in P:
        m.append(f'  {p["id"]}["{p["name"].replace(chr(34), chr(39))}{years(p)}"]')
    for p in P:
        for r in p.get("parents", []):
            m.append(f'  {r["id"]} {"-->" if r["status"]=="confirmed" else "-.->|"+r["status"]+"|"} {p["id"]}')
        for r in p.get("spouses", []):
            m.append(f'  {p["id"]} {"---" if r["status"]=="confirmed" else "-.-"} {r["id"]}')
    m.append("```")
    (out_dir / "TREE.md").write_text("\n".join(m) + "\n", encoding="utf-8")

    SAFE_URL_RE = re.compile(r'^(?:https?://|documents/|ancestry/media/)')
    safe_url = lambda u: u if (u and SAFE_URL_RE.match(u) and '..' not in u.split('/')) else ''

    def link(s):
        x = S[s]
        lf = safe_url(x.get("local_file", ""))
        u = safe_url(x.get("url", ""))
        if lf:
            out = f'[{x["title"]}]({lf})'
            if u and u != lf:
                out += f' ([Original archive]({u}))'
            return out
        return f'[{x["title"]}]({u})' if u else x["title"]

    o = ["# People", ""]
    for g in sorted({p["gen"] for p in P}):
        o += [f"## Generation {g}", ""]
        for p in [x for x in P if x["gen"] == g]:
            o.append(f'### {p["name"]}{years(p)}')
            for k, l in (("born", "Born"), ("birthplace", "Birthplace"), ("died", "Died"), ("buried", "Buried")):
                if p.get(k):
                    o.append(f"- {l}: {p[k]}")
            for k, l in (("parents", "Parent"), ("spouses", "Spouse")):
                for r in p.get(k, []):
                    tag = " (divorced)" if r.get("divorced") else (" (partner)" if r.get("partner") else "")
                    o.append(f'- {l}: {by[r["id"]]["name"]}{tag} [{r["status"]}]')
            if p.get("other_names"):
                o.append("- Also recorded as: " + "; ".join(f'{x["name"]} ({x["where"]})' for x in p["other_names"]))
            if not _is_child(p) and p.get("careers"):
                for c in p["careers"]:
                    desc = " — ".join(filter(None, [c.get("role"), c.get("org"), c.get("years"), c.get("place")]))
                    conf = f' [{c["confidence"]}]' if c.get("confidence") else ""
                    src = f' (Source: {link(c["source"])})' if c.get("source") in S else ""
                    summ = f' — {c["summary"]}' if c.get("summary") else ""
                    o.append(f"- Career: {desc}{conf}{summ}{src}")
            if not _is_child(p) and p.get("news"):
                for nw in p["news"]:
                    u = nw.get("url") or (S.get(nw.get("source", ""), {}).get("url", ""))
                    lbl = f'[{nw["title"]}]({u})' if u else nw["title"]
                    meta = ", ".join(filter(None, [nw.get("publication"), nw.get("date")]))
                    conf = f' [{nw["confidence"]}]' if nw.get("confidence") else ""
                    src = f' (Source: {link(nw["source"])})' if nw.get("source") in S else ""
                    o.append(f'- In the News: {lbl}' + (f' ({meta})' if meta else '') + conf + (f' — {nw["summary"]}' if nw.get("summary") else '') + src)
            all_notes = list(p.get("notes", [])) + [n for n in p.get("public_notes", []) if n not in p.get("notes", [])]
            o += [f"- {n}" for n in all_notes]
            o.append("- Sources: " + "; ".join(link(s) for s in p["sources"]))
            o.append("")
    (out_dir / "PEOPLE.md").write_text("\n".join(o), encoding="utf-8")

    # Fallback HTML
    e = html.escape
    MD_LINK = re.compile(r'\[([^\]]+)\]\(((?:https?://|documents/|ancestry/media/)(?:[^\s()]+|\([^\s()]*\))+)\)')

    def render_note(s):
        out, last = [], 0
        for match in MD_LINK.finditer(s or ""):
            out.append(e(s[last:match.start()]))
            out.append(f'<a href="{e(match.group(2))}" target="_blank" rel="noopener noreferrer">{e(match.group(1))}</a>')
            last = match.end()
        out.append(e((s or "")[last:]))
        return "".join(out)

    h = [
        f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)}</title>',
        '<style>:root{color-scheme:light dark}body{font:15px/1.45 system-ui;margin:0;padding:20px}h1{margin:0 0 4px}.g{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 6px}h2{font-size:14px;opacity:.6;margin:22px 0 8px}details{border:1px solid #8886;border-radius:10px;padding:8px 12px;max-width:340px;transition:border-color .18s ease,box-shadow .18s ease,transform .18s ease}details:hover{border-color:#c608}details[open]{border-color:#c60;box-shadow:0 4px 14px #00000014}details[open]>:not(summary){animation:fi .2s ease}summary{cursor:pointer}.s{font-size:12px;opacity:.7}@keyframes fi{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}</style>',
        f'<h1>{e(title)}</h1><div class="s">Tap a person. Each link says confirmed, probable or unproven.</div>',
    ]
    for g in sorted({p["gen"] for p in P}):
        h.append(f'<h2>{g}. {e(names.get(g, ""))}</h2><div class="g">')
        for p in [x for x in P if x["gen"] == g]:
            h.append(f'<details><summary>{e(p["name"] + years(p))}</summary>')
            # Same rule as the explorer: living people keep names and relationships only in this page.
            reduced = _is_child(p) or is_living_privacy(p, rules)
            for k in () if reduced else ("born", "birthplace", "died", "buried"):
                if p.get(k):
                    h.append(f"<div>{k}: {e(p[k])}</div>")
            for k in ("parents", "spouses"):
                for r in p.get(k, []):
                    tag = " (divorced)" if r.get("divorced") else (" (partner)" if r.get("partner") else "")
                    h.append(f'<div>{k[:-1]}: {e(by[r["id"]]["name"])}{tag} ({r["status"]})</div>')
            if reduced:
                h.append("</details>")
                continue
            if p.get("other_names"):
                h.append('<div class=s>Also recorded as: ' + "; ".join(f'{e(x["name"])} ({e(x["where"])})' for x in p["other_names"]) + "</div>")
            if not _is_child(p) and p.get("careers"):
                for c in p["careers"]:
                    desc = e(" — ".join(filter(None, [c.get("role"), c.get("org"), c.get("years"), c.get("place")])))
                    conf = f' [{e(c["confidence"])}]' if c.get("confidence") else ""
                    cs = S.get(c.get("source", ""))
                    src = ""
                    if cs:
                        cu = safe_url(cs.get("url", ""))
                        src = f' (Source: <a href="{e(cu)}" target="_blank" rel="noopener noreferrer">{e(cs["title"])}</a>)' if cu else f' (Source: {e(cs["title"])})'
                    h.append(f'<div class=s>Career: {desc}{conf}{src}</div>')
            if not _is_child(p) and p.get("news"):
                for nw in p["news"]:
                    u = safe_url(nw.get("url") or (S.get(nw.get("source", ""), {}).get("url", "")))
                    meta = ", ".join(filter(None, [nw.get("publication"), nw.get("date")]))
                    ttl = f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer">{e(nw["title"])}</a>' if u else e(nw["title"])
                    conf = f' [{e(nw["confidence"])}]' if nw.get("confidence") else ""
                    ns = S.get(nw.get("source", ""))
                    src = f' (Source: {e(ns["title"])})' if ns else ""
                    h.append(f'<div class=s>News: {ttl}' + (f' ({e(meta)})' if meta else '') + conf + src + '</div>')
            all_notes = list(p.get("notes", [])) + [n for n in p.get("public_notes", []) if n not in p.get("notes", [])]
            h += [f"<div class=s>{render_note(n)}</div>" for n in all_notes]
            for s in p["sources"]:
                x = S[s]
                xlf = safe_url(x.get("local_file", ""))
                xu = safe_url(x.get("url", ""))
                if xlf:
                    orig = f' (<a href="{e(xu)}" target="_blank" rel="noopener noreferrer">Original archive &#8599;</a>)' if (xu and xu != xlf) else ""
                    h.append(
                        f'<div class=s><a href="{e(xlf)}" target="_blank" rel="noopener noreferrer">{e(x["title"])}</a>{orig}</div>'
                    )
                elif xu:
                    h.append(
                        f'<div class=s><a href="{e(xu)}" target="_blank" rel="noopener noreferrer">{e(x["title"])}</a></div>'
                    )
                else:
                    h.append(f'<div class=s>{e(x["title"])}</div>')
            h.append("</details>")
        h.append("</div>")
    (out_dir / "index.html").write_text("\n".join(h), encoding="utf-8")
    print(len(P), "people,", len(S), "sources OK")


if __name__ == "__main__":
    main()
