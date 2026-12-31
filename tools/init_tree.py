#!/usr/bin/env python3
"""Scaffold a privacy-safe, integrity-clean private family tree repository in one command.

Usage:
  python3 engine/tools/init_tree.py --out . --family "Alder" --root "Sam Alder" \\
    --root-born 1982 --root-place "Illinois, United States" \\
    --parent "Arthur Alder|1948|2019|Chicago, Illinois, United States" \\
    --ancestor "Heinrich Alder|1920|1995|Munich, Germany"
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import sys
import unicodedata

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from privacy_rules import extract_year, living_place

DEFAULT_GITIGNORE = """# Family Tree Engine generated / local artifacts
__pycache__/
*.pyc
research.db
.env*
public/
"""


_SLUG_PRE = str.maketrans({"й": "y", "ї": "yi", "ё": "e", "ў": "u"})
_SLUG_EXTRA = str.maketrans({
    "ł": "l", "Ł": "l", "đ": "d", "Đ": "d", "ð": "d", "Ð": "d",
    "ø": "o", "Ø": "o", "æ": "ae", "Æ": "ae", "þ": "th", "Þ": "th", "ı": "i",
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "і": "i", "ї": "yi", "є": "ye", "ґ": "g", "ў": "u",
    "ә": "a", "ғ": "gh", "қ": "q", "ң": "ng", "ө": "o", "ұ": "u", "ү": "u", "һ": "h", "ə": "a",
    "ђ": "dj", "ј": "j", "љ": "lj", "њ": "nj", "ћ": "c", "џ": "dz",
    "α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th",
    "ι": "i", "κ": "k", "λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p",
    "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "φ": "f", "χ": "ch", "ψ": "ps", "ω": "o",
    "ا": "a", "أ": "a", "إ": "i", "آ": "a", "ب": "b", "ت": "t", "ث": "th", "ج": "j",
    "ح": "h", "خ": "kh", "د": "d", "ذ": "dh", "ر": "r", "ز": "z", "س": "s", "ش": "sh",
    "ص": "s", "ض": "d", "ط": "t", "ظ": "z", "ع": "a", "غ": "gh", "ف": "f", "ق": "q",
    "ك": "k", "ک": "k", "ل": "l", "م": "m", "ن": "n", "ه": "h", "ہ": "h", "ھ": "h",
    "ة": "a", "و": "w", "ي": "y", "ی": "y", "ى": "a", "ے": "e", "ں": "n",
    "پ": "p", "چ": "ch", "ژ": "zh", "گ": "g", "ٹ": "t", "ڈ": "d", "ڑ": "r",
    # Devanagari
    "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au",
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v",
    "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ं": "n", "ँ": "n", "ः": "h", "्": "",
    # Bengali
    "অ": "a", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u", "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou",
    "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "চ": "ch", "ছ": "chh", "জ": "j", "ঝ": "jh",
    "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n", "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
    "প": "p", "ফ": "ph", "ব": "b", "ভ": "bh", "ম": "m", "য": "j", "র": "r", "ল": "l",
    "শ": "sh", "ষ": "sh", "স": "s", "হ": "h", "\u09dc": "r", "\u09df": "y",
    "া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou", "ং": "ng", "্": "",
    # Tamil
    "அ": "a", "ஆ": "a", "இ": "i", "ஈ": "i", "உ": "u", "ஊ": "u", "எ": "e", "ஏ": "e", "ஐ": "ai", "ஒ": "o", "ஓ": "o", "ஔ": "au",
    "க": "k", "ங": "ng", "ச": "ch", "ஜ": "j", "ஞ": "ny", "ட": "t", "ண": "n", "த": "t", "ந": "n", "ன": "n",
    "ப": "p", "ம": "m", "ய": "y", "ர": "r", "ற": "r", "ல": "l", "ள": "l", "ழ": "zh", "வ": "v", "ஷ": "sh", "ஸ": "s", "ஹ": "h",
    "ா": "a", "ி": "i", "ீ": "i", "ு": "u", "ூ": "u", "ெ": "e", "ே": "e", "ை": "ai", "ொ": "o", "ோ": "o", "ௌ": "au", "்": "",
    # Hebrew / Yiddish
    "א": "a", "ב": "b", "ג": "g", "ד": "d", "ה": "h", "ו": "v", "ז": "z", "ח": "ch", "ט": "t", "י": "y",
    "כ": "k", "ך": "k", "ל": "l", "מ": "m", "ם": "m", "נ": "n", "ן": "n", "ס": "s", "ע": "a",
    "פ": "p", "ף": "f", "צ": "ts", "ץ": "ts", "ק": "k", "ר": "r", "ש": "sh", "ת": "t",
    # Armenian
    "ա": "a", "բ": "b", "գ": "g", "դ": "d", "ե": "e", "զ": "z", "է": "e", "ը": "y", "թ": "t", "ժ": "zh",
    "ի": "i", "լ": "l", "խ": "kh", "ծ": "ts", "կ": "k", "հ": "h", "ձ": "dz", "ղ": "gh", "ճ": "ch", "մ": "m",
    "յ": "y", "ն": "n", "շ": "sh", "ո": "o", "չ": "ch", "պ": "p", "ջ": "j", "ռ": "r", "ս": "s", "վ": "v",
    "տ": "t", "ր": "r", "ց": "ts", "ւ": "v", "փ": "p", "ք": "k", "և": "ev", "օ": "o", "ֆ": "f",
    # Georgian (Mkhedruli)
    "ა": "a", "ბ": "b", "გ": "g", "დ": "d", "ე": "e", "ვ": "v", "ზ": "z", "თ": "t", "ი": "i", "კ": "k",
    "ლ": "l", "მ": "m", "ნ": "n", "ო": "o", "პ": "p", "ჟ": "zh", "რ": "r", "ს": "s", "ტ": "t", "უ": "u",
    "ფ": "p", "ქ": "k", "ღ": "gh", "ყ": "q", "შ": "sh", "ჩ": "ch", "ც": "ts", "ძ": "dz", "წ": "ts",
    "ჭ": "ch", "ხ": "kh", "ჯ": "j", "ჰ": "h",
})

_GEEZ_STARTS = {
    0x1200: "h", 0x1208: "l", 0x1210: "h", 0x1218: "m", 0x1220: "s", 0x1228: "r",
    0x1230: "s", 0x1238: "sh", 0x1240: "q", 0x1250: "q", 0x1260: "b", 0x1268: "v",
    0x1270: "t", 0x1278: "ch", 0x1280: "h", 0x1290: "n", 0x1298: "ny", 0x12A0: "a",
    0x12A8: "k", 0x12B8: "k", 0x12C8: "w", 0x12D0: "a", 0x12D8: "z", 0x12E0: "zh",
    0x12E8: "y", 0x12F0: "d", 0x1300: "j", 0x1308: "g", 0x1320: "t", 0x1328: "ch",
    0x1330: "p", 0x1338: "ts", 0x1340: "ts", 0x1348: "f", 0x1350: "p",
}
_GEEZ_VOW = ("e", "u", "i", "a", "e", "", "o", "wa")


def _translit_geez(s: str) -> str:
    if not any(0x1200 <= ord(c) <= 0x135A for c in s):
        return s
    out = []
    for c in s:
        o = ord(c)
        if 0x1200 <= o <= 0x135A:
            base = _GEEZ_STARTS.get(o & ~7)
            if base is not None:
                v = _GEEZ_VOW[o & 7]
                out.append(base if (base == "a" and (o & 7) in (0, 3)) else base + v)
                continue
        out.append(c)
    return "".join(out)


def slugify_id(name: str, existing: set[str], fallback: str = "person") -> str:
    """Return a unique ASCII lowercase snake_case person ID (falls back cleanly for non-Latin scripts)."""
    pre = _translit_geez((name or "").casefold()).translate(_SLUG_PRE).replace("\u02bb", "").replace("\u02bc", "")
    decomposed = "".join(
        c for c in unicodedata.normalize("NFKD", pre)
        if not (
            (0x0300 <= ord(c) <= 0x036F)
            or (0x0591 <= ord(c) <= 0x05C7)
            or (0x064B <= ord(c) <= 0x065F)
            or ord(c) == 0x0670
        )
    )
    norm = decomposed.translate(_SLUG_EXTRA).encode("ascii", "ignore").decode("ascii")
    base = re.sub(r"[^a-z0-9]+", "_", norm).strip("_") or fallback
    if base not in existing:
        existing.add(base)
        return base
    i = 2
    while f"{base}_{i}" in existing:
        i += 1
    cid = f"{base}_{i}"
    existing.add(cid)
    return cid


def _parse_person_spec(spec: str) -> tuple[str, str, str, str, str]:
    """Parse 'Name|born|died|birthplace[|parent_id]' (fields after Name optional)."""
    parts = [p.strip() for p in spec.split("|")]
    while len(parts) < 5:
        parts.append("")
    name, born, died, birthplace, parent_id = parts[0], parts[1], parts[2], parts[3], parts[4]
    if not name:
        raise ValueError(f"Person spec missing name: {spec!r}")
    return name, born, died, birthplace, parent_id


def _sanitize_living_born(born: str) -> str:
    """Keep birth year only for living people (privacy invariant)."""
    if not born:
        return ""
    yr = extract_year(born)
    return str(yr) if yr else ""


def _sanitize_living_place(place: str) -> str:
    """Reduce a living person's place to region/country only (or country only when unsure)."""
    if not place:
        return ""
    return living_place(place)


def scaffold_tree(
    out_dir: pathlib.Path,
    family: str,
    root_name: str,
    root_id: str = "",
    root_born: str = "",
    root_place: str = "",
    name_order: str = "",
    parents: list[str] | None = None,
    ancestors: list[str] | None = None,
    overwrite: bool = False,
) -> dict:
    """Create starter site.json, people.json, sources.json, research_ledger.json, documents/, .gitignore."""
    out_dir = pathlib.Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    protected = [out_dir / "site.json", out_dir / "people.json", out_dir / "sources.json"]
    if not overwrite:
        existing_files = [p.name for p in protected if p.exists()]
        if existing_files:
            raise FileExistsError(
                f"Refusing to overwrite existing files in {out_dir}: {', '.join(existing_files)} "
                "(pass --overwrite to replace)"
            )

    used_ids: set[str] = set()
    resolved_root_id = slugify_id(root_id or root_name, used_ids, fallback="root")
    root_parts = root_name.strip().split()
    if name_order == "family-first" and len(root_parts) >= 2:
        first_name = " ".join(root_parts[1:])
        family_clean = family.strip() or root_parts[0]
    else:
        first_name = root_parts[0] if root_parts else "Your"
        family_clean = family.strip() or (root_parts[-1] if root_parts else "My")
    title = family_clean if family_clean.lower().endswith("family tree") else f"{family_clean} Family Tree"
    family_name = family_clean if family_clean.lower().endswith("family tree") else f"{family_clean} family tree"

    people: list[dict] = []
    root_person: dict = {
        "id": resolved_root_id,
        "name": root_name.strip(),
        "gen": 0,
        "living": True,
        "adult": True,
        "sources": ["src_family_seed"],
    }
    clean_root_born = _sanitize_living_born(root_born)
    if clean_root_born:
        root_person["born"] = clean_root_born
    clean_root_place = _sanitize_living_place(root_place)
    if clean_root_place:
        root_person["birthplace"] = clean_root_place

    parent_links: list[dict] = []
    parent_records: list[dict] = []
    parent_by_id: dict[str, dict] = {}
    for spec in parents or []:
        name, born, died, birthplace, _ = _parse_person_spec(spec)
        pid = slugify_id(name, used_ids, fallback="parent")
        is_living = not bool(died)
        rec: dict = {
            "id": pid,
            "name": name,
            "gen": 1,
            "living": is_living,
            "sources": ["src_family_seed"],
        }
        if is_living:
            rec["adult"] = True
            cb = _sanitize_living_born(born)
            if cb:
                rec["born"] = cb
            cp = _sanitize_living_place(birthplace)
            if cp:
                rec["birthplace"] = cp
        else:
            if born:
                rec["born"] = born
            if died:
                rec["died"] = died
            if birthplace:
                rec["birthplace"] = birthplace
        parent_records.append(rec)
        parent_by_id[pid] = rec
        parent_links.append({"id": pid, "status": "confirmed"})

    # If ancestors are supplied without any --parent, auto-create a minimal living
    # placeholder parent so the pedigree tree and research.py queue/bottlenecks
    # connect root -> parent -> ancestors right on Turn 1.
    if ancestors and not parent_records:
        ph_id = slugify_id("parent_placeholder", used_ids, fallback="parent")
        ph_rec: dict = {
            "id": ph_id,
            "name": "Parent",
            "gen": 1,
            "living": True,
            "adult": True,
            "sources": ["src_family_seed"],
        }
        parent_records.append(ph_rec)
        parent_by_id[ph_id] = ph_rec
        parent_links.append({"id": ph_id, "status": "confirmed"})

    if parent_links:
        root_person["parents"] = parent_links

    people.append(root_person)
    people.extend(parent_records)

    ancestor_ids: list[str] = []
    for spec in ancestors or []:
        name, born, died, birthplace, target_parent_id = _parse_person_spec(spec)
        aid = slugify_id(name, used_ids, fallback="ancestor")
        rec = {
            "id": aid,
            "name": name,
            "gen": 2,
            "living": False,
            # Always set died so privacy_rules.is_living_privacy() never
            # conservatively redacts an undated deceased ancestor at gen <= 3.
            "died": died or "deceased",
            "sources": ["src_family_seed"],
        }
        if born:
            rec["born"] = born
        if birthplace:
            rec["birthplace"] = birthplace
        people.append(rec)
        ancestor_ids.append(aid)

        # Wire ancestor as a parent of the specified parent (or first parent)
        attach_parent = parent_by_id.get(target_parent_id) if target_parent_id else (parent_records[0] if parent_records else None)
        if attach_parent is not None:
            attach_parent.setdefault("parents", []).append({"id": aid, "status": "confirmed"})

    site: dict = {
        "languages": ["en"],
        "title": title,
        "family_name": family_name,
        "admin_name": first_name,
        "root_ids": [resolved_root_id],
        "overview_subtitle_en": "Explore {first}'s family history, migrations, and cited records.",
        "default_region": "World",
    }
    if name_order in ("given-first", "family-first"):
        site["name_conventions"] = {"default_order": name_order}

    sources = {
        "src_family_seed": {
            "title": "Initial family seed notes",
        }
    }

    today = datetime.date.today().isoformat()
    ledger = {
        "description": f"Research ledger for {title}.",
        "updated": today,
        "exhausted_searches": [],
        "negative_archives": [],
        "ruled_out": [],
        "spelling_variants": {},
        "checked_news_careers": {},
    }

    (out_dir / "site.json").write_text(json.dumps(site, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "people.json").write_text(json.dumps(people, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "sources.json").write_text(json.dumps(sources, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "research_ledger.json").write_text(
        json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "documents").mkdir(parents=True, exist_ok=True)

    gitignore_path = out_dir / ".gitignore"
    if not gitignore_path.exists():
        gitignore_path.write_text(DEFAULT_GITIGNORE, encoding="utf-8")

    return {
        "out_dir": str(out_dir),
        "root_id": resolved_root_id,
        "parent_ids": [p["id"] for p in parent_records],
        "ancestor_ids": ancestor_ids,
        "people_count": len(people),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Scaffold a privacy-safe private family tree repo.")
    ap.add_argument("--out", default=".", help="Target family data repo directory (default: .)")
    ap.add_argument("--family", required=True, help="Family name (e.g. 'Alder')")
    ap.add_argument("--root", required=True, help="Root person's full name (e.g. 'Sam Alder')")
    ap.add_argument("--root-id", default="", help="Optional ASCII person ID for root (helpful for non-Latin names)")
    ap.add_argument("--root-born", default="", help="Root person's birth year (year only; exact dates stripped)")
    ap.add_argument("--root-place", default="", help="Root person's region/country (towns automatically stripped)")
    ap.add_argument(
        "--name-order",
        choices=("given-first", "family-first"),
        default="",
        help="Optional default name display order in site.json",
    )
    ap.add_argument(
        "--parent",
        action="append",
        default=[],
        help="Parent spec 'Name|born|died|birthplace' (repeatable; living if died is empty)",
    )
    ap.add_argument(
        "--ancestor",
        action="append",
        default=[],
        help="Deceased ancestor spec 'Name|born|died|birthplace' (repeatable; gen=2)",
    )
    ap.add_argument("--overwrite", action="store_true", help="Overwrite existing starter files")
    args = ap.parse_args()

    res = scaffold_tree(
        out_dir=pathlib.Path(args.out),
        family=args.family,
        root_name=args.root,
        root_id=args.root_id,
        root_born=args.root_born,
        root_place=args.root_place,
        name_order=args.name_order,
        parents=args.parent,
        ancestors=args.ancestor,
        overwrite=args.overwrite,
    )
    print(f"Initialized family tree in {res['out_dir']} ({res['people_count']} people)")
    print(f"  root_id:      {res['root_id']}")
    if res["parent_ids"]:
        print(f"  parent_ids:   {', '.join(res['parent_ids'])}")
    if res["ancestor_ids"]:
        print(f"  ancestor_ids: {', '.join(res['ancestor_ids'])}")
    print("Next: research deceased ancestors, add verified facts/citations, then run:")
    print("  python3 engine/sync.py --data . --out . && python3 engine/check_integrity.py --data .")


if __name__ == "__main__":
    main()
