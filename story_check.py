#!/usr/bin/env python3
"""Fail when a written Family Story chapter drifts back into a list of names or breaks schema/privacy rules.

Run from any data folder:  python3 engine/story_check.py --data .
Limits and the reasons for them are in docs/STORY_GUIDE.md.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
CHAPTER_WORDS, CHAPTER_PEOPLE = 450, 10
PARA_WORDS, PARA_PEOPLE = 95, 4
SENT_PEOPLE, SENT_YEARS = 3, 2
CAPTION_CHARS = 80
SCENES = 2
SERVICE_WORDS = 60

LINK = re.compile(r'\[\[([^|\]]+)\|([^\]]+)\]\]')
NOTE = re.compile(r'\[\^([A-Za-z0-9_-]+)\]')
YEAR = re.compile(r'\b(?:1[5-9]|20)\d\d\b')
FULL_DATE = re.compile(r'\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b', re.I)
FULL_DATE_ES = re.compile(r'\b\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)\s+de\s+\d{4}\b', re.I)
ABBR = re.compile(r'\b(?:St|Sr|Jr|Mr|Mrs|Dr|S|W|U)\.')


WORD = re.compile(r'[\w\u0590-\u05ff\u0900-\u109f\u1200-\u137f\u1780-\u17ff]+')
_NON_BOUND_RE = re.compile(r'[\u0e00-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff]')


def fold(s):
    if s.isascii():
        return s.lower()
    s2 = s.replace('\u02bb', '').replace('\u02bc', '')
    stripped = ''.join(
        c for c in unicodedata.normalize('NFKD', s2)
        if not (
            (0x0300 <= ord(c) <= 0x036F)
            or (0x0591 <= ord(c) <= 0x05C7)
            or (0x064B <= ord(c) <= 0x065F)
            or ord(c) == 0x0670
        )
    )
    return unicodedata.normalize('NFC', stripped).lower()


def load_names(people):
    """Full names, so that a name typed without a link still counts."""
    names = {}
    for p in people:
        parts = re.sub(r'\([^)]*\)|"[^"]*"', ' ', p.get('name') or '').split()
        if len(parts) > 1:
            names[fold(f'{parts[0]} {parts[-1]}')] = p['id']
            if len(parts) > 2:
                names[fold(' '.join(parts))] = p['id']
    return names


def _name_rx(n):
    if _NON_BOUND_RE.search(n):
        return re.compile(re.escape(n))
    return re.compile(rf'\b{re.escape(n)}\b')


def _build_name_index(names):
    """Index full names by (first_token, last_token) for O(words) matching."""
    by_pair = {}
    fallback = []
    for n, pid in names.items():
        toks = WORD.findall(n)
        rx = _name_rx(n)
        if _NON_BOUND_RE.search(n):
            fallback.append((pid, rx))
        elif len(toks) >= 2:
            by_pair.setdefault((toks[0], toks[-1]), []).append((pid, rx))
        else:
            fallback.append((pid, rx))
    first_toks = frozenset(k[0] for k in by_pair)
    by_first = {}
    for (a, b), items in by_pair.items():
        by_first.setdefault(a, []).append((b, items))
    return first_toks, by_first, fallback


def people_in(text, names, name_index=None):
    found = {m.group(1) for m in LINK.finditer(text)}
    rest = fold(LINK.sub(' ', text))
    if name_index is None:
        found |= {pid for n, pid in names.items() if _name_rx(n).search(rest)}
        return found
    first_toks, by_first, fallback = name_index
    toks = set(WORD.findall(rest))
    for a in toks & first_toks:
        for b, items in by_first[a]:
            if b in toks:
                for pid, rx in items:
                    if pid not in found and rx.search(rest):
                        found.add(pid)
    for pid, rx in fallback:
        if pid not in found and rx.search(rest):
            found.add(pid)
    return found


def plain(text):
    return NOTE.sub('', LINK.sub(lambda m: m.group(2), text))


def sentences(text):
    text = ABBR.sub(lambda m: m.group(0)[:-1] + '\u0001', NOTE.sub('', text))
    return [s for s in re.split(r'(?<=[.!?])["”»]?\s+', text) if s]


def load(data_dir, name, default):
    path = data_dir / name
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def check_photo(data_dir, photo, where, req_langs=('en',)):
    """A chapter photo needs its file, a credit, a short caption and, unless it is a family photo, a source."""
    errors = []
    if not (data_dir / str(photo.get('url', ''))).is_file():
        errors.append(f'{where}: photo file is missing')
    own = str(photo.get('url', '')).startswith('documents/family_photos/')
    if not photo.get('credit') or not (own or str(photo.get('source', '')).startswith('https://')):
        errors.append(f'{where}: photo needs a credit and, unless it is your own family photo, a source link')
    for lang in req_langs:
        text = (photo.get('caption') or {}).get(lang, '')
        if not text or len(text) > CAPTION_CHARS:
            errors.append(f'{where}: {lang} photo caption must be 1 to {CAPTION_CHARS} characters')
    return errors


def unillustrated(data_dir):
    """Chapters with no photo of a place or event yet. A reminder, not a failure."""
    return [ch['id'] for ch in load(data_dir, 'stories.json', {}).get('chapters', [])
            if not any(b.get('type') == 'scene' for b in ch.get('blocks', []))]


def check(data_dir):
    if str(ENGINE) not in sys.path:
        sys.path.insert(0, str(ENGINE))
    from privacy_rules import (
        EMAIL_RE,
        PHONE_RE,
        ZIP_RE,
        is_child_person,
        is_living_privacy,
        is_private_site_source,
        load_site_and_rules,
        spanish_enabled,
    )

    data = load(data_dir, 'stories.json', {})
    people = load(data_dir, 'people.json', [])
    sources = load(data_dir, 'sources.json', {})
    site, rules = load_site_and_rules(data_dir)
    es_on = spanish_enabled(site)
    req_langs = ('en', 'es') if es_on else ('en',)
    by_id = {p['id']: p for p in people if p.get('id')}
    living = {p['id'] for p in people if is_living_privacy(p, rules)}
    children = {p['id'] for p in people if is_child_person(p)}
    names = load_names(people)
    name_index = _build_name_index(names)
    hidden = {k for k, v in sources.items() if is_private_site_source(k, v.get('title', ''), rules)}
    errors = []

    def check_pii(text, where, has_living=False):
        if not text:
            return
        if 'private_archive' in text.lower():
            errors.append(f'{where}: references private_archive')
        if '@' in text and EMAIL_RE.search(text):
            errors.append(f'{where}: contains email address')
        if PHONE_RE.search(text):
            errors.append(f'{where}: contains phone number')
        if ZIP_RE.search(text):
            errors.append(f'{where}: contains ZIP code')
        if has_living:
            pt = plain(text)
            if FULL_DATE.search(pt) or FULL_DATE_ES.search(pt):
                errors.append(f'{where}: exact date in text that names a living person')

    parts = data.get('parts') or []
    part_ids = set()
    for idx, pt in enumerate(parts):
        if not isinstance(pt, dict) or not pt.get('id'):
            errors.append(f'parts[{idx}]: missing id')
            continue
        pid = str(pt['id'])
        part_ids.add(pid)
        ttl = pt.get('title') or {}
        for lang in req_langs:
            if not str(ttl.get(lang) or '').strip():
                errors.append(f'parts[{idx}] ({pid}): missing title.{lang}')
        for field in ('title', 'subtitle'):
            val = pt.get(field) or {}
            if isinstance(val, dict):
                for lang in ('en', 'es'):
                    check_pii(str(val.get(lang) or ''), f'parts[{idx}] {field}.{lang}')
    fw = data.get('foreword')
    if isinstance(fw, dict):
        for lang in ('en', 'es'):
            ftxt = str(fw.get(lang) or '')
            if ftxt:
                fwho = people_in(ftxt, names, name_index)
                if fwho & children:
                    errors.append(f'foreword.{lang}: mentions under-13 child ({", ".join(sorted(fwho & children))})')
                check_pii(ftxt, f'foreword.{lang}', has_living=bool(fwho & living))
                if '\u2014' in ftxt:
                    errors.append(f'foreword.{lang}: contains em dash (use commas, periods, or colons instead)')

    chapters = data.get('chapters', [])
    chapter_ids = {ch.get('id') for ch in chapters if ch.get('id')}
    before_edges = {}

    for ch in chapters:
        cid, everyone, words = ch['id'], set(), 0
        pt_id = ch.get('part')
        if pt_id and part_ids and pt_id not in part_ids:
            errors.append(f'{cid}: part {pt_id!r} is not in parts[]')
        bp = ch.get('branch_person')
        if bp:
            if bp not in by_id:
                errors.append(f'{cid}: branch_person {bp!r} is not in people.json')
            elif bp in children:
                errors.append(f'{cid}: branch_person {bp!r} is under 13')
        bef = ch.get('before')
        if bef:
            if bef == cid:
                errors.append(f'{cid}: before references itself')
            elif bef not in chapter_ids:
                errors.append(f'{cid}: before target {bef!r} does not exist')
            else:
                before_edges[cid] = bef
        for sid in ch.get('sources') or []:
            if sid not in sources or sid in hidden:
                errors.append(f'{cid}: chapter source {sid} is not shown on the site')
        roles = ch.get('tree_roles') or {}
        if not isinstance(roles, dict):
            errors.append(f'{cid}: tree_roles must be a dict')
            roles = {}
        for rpid, rval in roles.items():
            if rpid not in by_id:
                errors.append(f'{cid}: tree_roles key {rpid!r} is not in people.json')
            elif rpid in children:
                errors.append(f'{cid}: tree_roles key {rpid!r} is under 13')
            if not isinstance(rval, dict) or any(not str(rval.get(lc) or '').strip() for lc in req_langs):
                need = 'both non-empty en and es' if es_on else 'non-empty en'
                errors.append(f'{cid}: tree_roles[{rpid!r}] needs {need}')

        linked_in_ch = set()
        for i, b in enumerate(ch.get('blocks', [])):
            btype = b.get('type')
            where = f'{cid} block {i}'
            if btype == 'crop':
                if not (data_dir / str(b.get('url', ''))).is_file():
                    errors.append(f'{where}: crop file is missing')
                box = b.get('box')
                if not isinstance(box, list) or len(box) != 4:
                    errors.append(f'{where}: crop box must be a 4-number list')
                cap = b.get('caption') or {}
                for lang in req_langs:
                    text = (cap.get(lang) or '').strip()
                    if not text or len(text) > CAPTION_CHARS:
                        errors.append(f'{where}: {lang} crop caption must be 1 to {CAPTION_CHARS} characters')
                for lang in ('en', 'es'):
                    text = (cap.get(lang) or '').strip()
                    if text:
                        check_pii(text, f'{where} caption.{lang}')
            elif btype == 'scans':
                items = b.get('items')
                if not isinstance(items, list) or not items:
                    errors.append(f'{where}: scans block needs a non-empty items list')
                else:
                    for j, it in enumerate(items):
                        if not isinstance(it, dict) or not (data_dir / str(it.get('u', ''))).is_file():
                            errors.append(f'{where} item {j}: scan file is missing')
                        if not isinstance(it, dict) or not str(it.get('t') or '').strip():
                            errors.append(f'{where} item {j}: scan title t is required')
            elif btype == 'map':
                ttl = b.get('title') or {}
                for lang in req_langs:
                    if not str(ttl.get(lang) or '').strip():
                        errors.append(f'{where}: map title.{lang} is required')
                pts = b.get('points')
                if not isinstance(pts, list) or len(pts) < 2:
                    errors.append(f'{where}: map needs at least 2 points')
            elif btype == 'scene':
                errors += check_photo(data_dir, b, where, req_langs=req_langs)
                scenes = sum(1 for x in ch.get('blocks', [])[:i + 1] if x.get('type') == 'scene')
                if scenes == SCENES + 1:
                    errors.append(f'{cid}: more than {SCENES} photos of places or events')
            if btype not in ('p', 'quote'):
                continue
            en, es = b.get('en', ''), b.get('es', '')
            if es_on and (not en or not es):
                errors.append(f'{where}: needs both English and Spanish')
                continue
            if not en:
                errors.append(f'{where}: needs English text')
                continue
            if es:
                for rx, label in ((LINK, 'links'), (NOTE, 'footnotes')):
                    key = lambda t: sorted({m.group(1) for m in rx.finditer(t)})
                    if key(en) != key(es):
                        errors.append(f'{where}: English and Spanish {label} differ')
            for m in LINK.finditer(en):
                pid = m.group(1)
                linked_in_ch.add(pid)
                if pid not in by_id:
                    errors.append(f'{where}: link [[{pid}|...]] is not in people.json')
                elif pid in children:
                    errors.append(f'{where}: link [[{pid}|...]] references under-13 child')
            for sid in NOTE.findall(en):
                if sid not in (ch.get('sources') or []):
                    errors.append(f'{where}: footnote {sid} is not in the chapter sources')
                if sid not in sources or sid in hidden:
                    errors.append(f'{where}: footnote {sid} is not shown on the site')
            who, n = people_in(en, names, name_index), len(plain(en).split())
            if who & children:
                errors.append(f'{where}: mentions under-13 child ({", ".join(sorted(who & children))})')
            has_living = bool(who & living)
            check_pii(en, f'{where} (en)', has_living=has_living)
            check_pii(es, f'{where} (es)', has_living=has_living)
            if '\u2014' in en:
                errors.append(f'{where} (en): contains em dash (use commas, periods, or colons instead)')
            if '\u2014' in es:
                errors.append(f'{where} (es): contains em dash (use commas, periods, or colons instead)')
            if btype == 'quote':
                continue
            everyone |= who
            words += n
            if n > PARA_WORDS:
                errors.append(f'{where}: {n} words in one paragraph (limit {PARA_WORDS})')
            if len(who) > PARA_PEOPLE:
                errors.append(f'{where}: {len(who)} named people in one paragraph (limit {PARA_PEOPLE})')
            for s in sentences(en):
                shown = plain(s)[:60]
                if len(people_in(s, names, name_index)) > SENT_PEOPLE:
                    errors.append(f'{where}: more than {SENT_PEOPLE} people in "{shown}…"')
                if len(YEAR.findall(plain(s))) > SENT_YEARS:
                    errors.append(f'{where}: more than {SENT_YEARS} years in "{shown}…"')
        if ch.get('tree'):
            missing_roles = sorted(pid for pid in linked_in_ch if pid in by_id and pid not in roles)
            if missing_roles:
                errors.append(f'{cid}: tree=true chapter missing tree_roles for {", ".join(missing_roles)}')
        if words > CHAPTER_WORDS:
            errors.append(f'{cid}: {words} words (limit {CHAPTER_WORDS})')
        if len(everyone) > CHAPTER_PEOPLE:
            errors.append(f'{cid}: {len(everyone)} named people (limit {CHAPTER_PEOPLE})')

    # Detect cycles in before links
    for start in before_edges:
        seen = set()
        cur = start
        while cur in before_edges:
            if cur in seen:
                errors.append(f'before cycle detected involving {cur!r}')
                break
            seen.add(cur)
            cur = before_edges[cur]

    # Validate STORY.timeline entries
    for idx, ti in enumerate(data.get('timeline') or []):
        where = f'timeline[{idx}]'
        if not isinstance(ti, dict):
            errors.append(f'{where}: must be a dict')
            continue
        if not ti.get('year'):
            errors.append(f'{where}: missing year')
        ttl = ti.get('title') or {}
        body = ti.get('body') or {}
        for lang in req_langs:
            if not str(ttl.get(lang) or '').strip():
                errors.append(f'{where}: missing title.{lang}')
            if not str(body.get(lang) or '').strip():
                errors.append(f'{where}: missing body.{lang}')
        t_ch = ti.get('chapter')
        if t_ch and t_ch not in chapter_ids:
            errors.append(f'{where}: chapter {t_ch!r} does not exist')
        t_img = ti.get('image')
        if t_img and not (data_dir / str(t_img)).is_file():
            errors.append(f'{where}: image file {t_img!r} is missing')
        t_ppl = ti.get('people') or []
        for pid in t_ppl:
            if pid not in by_id:
                errors.append(f'{where}: people entry {pid!r} is not in people.json')
            elif pid in children:
                errors.append(f'{where}: people entry {pid!r} is under 13')
        t_living = any(pid in living for pid in t_ppl)
        for lang in ('en', 'es'):
            check_pii(str(ttl.get(lang) or ''), f'{where} title.{lang}', has_living=t_living)
            check_pii(str(body.get(lang) or ''), f'{where} body.{lang}', has_living=t_living)

    rules_data = load(data_dir, 'site_rules.json', {})
    for town, v in (rules_data.get('place_context') or {}).items():
        if isinstance(v, dict):
            for lang in ('en', 'es'):
                check_pii(str(v.get(lang) or ''), f'place_context {town}.{lang}')
            ab = v.get('about') or {}
            if isinstance(ab, dict):
                for lang in ('en', 'es'):
                    check_pii(str(ab.get(lang) or ''), f'place_context {town}.about.{lang}')
            if 'photo' in v:
                errors += check_photo(data_dir, v['photo'] or {}, f'place_context {town} photo', req_langs=req_langs)
    crossing = rules_data.get('crossing_note') or {}
    for lang in ('en', 'es'):
        check_pii(str(crossing.get(lang) or ''), f'crossing_note.{lang}')
    if 'photo' in crossing:
        errors += check_photo(data_dir, crossing['photo'] or {}, 'crossing_note photo', req_langs=req_langs)

    # Hand-written service moments that generated chapters quote verbatim
    for p in people:
        for c in p.get('careers') or []:
            story = c.get('story')
            if not story:
                continue
            where = f"{p['id']} career story"
            en, es = story.get('en', ''), story.get('es', '')
            if es_on and (not en or not es):
                errors.append(f'{where}: needs both English and Spanish')
            elif not en:
                errors.append(f'{where}: needs English text')
            if p['id'] in living or p['id'] in children:
                errors.append(f'{where}: stories are for people who have died')
            if es and sorted(m.group(1) for m in LINK.finditer(en)) != sorted(m.group(1) for m in LINK.finditer(es)):
                errors.append(f'{where}: English and Spanish links differ')
            for m in LINK.finditer(en):
                pid = m.group(1)
                if pid not in by_id:
                    errors.append(f'{where}: link [[{pid}|...]] is not in people.json')
                elif pid in children:
                    errors.append(f'{where}: link [[{pid}|...]] references under-13 child')
            check_pii(en, f'{where} (en)')
            check_pii(es, f'{where} (es)')
            if '\u2014' in en:
                errors.append(f'{where} (en): contains em dash (use commas, periods, or colons instead)')
            if '\u2014' in es:
                errors.append(f'{where} (es): contains em dash (use commas, periods, or colons instead)')
            if len(plain(en).split()) > SERVICE_WORDS:
                errors.append(f'{where}: over {SERVICE_WORDS} words')
    return errors


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data', default='.', type=Path)
    data_dir = ap.parse_args().data.resolve()
    problems = check(data_dir)
    bare = unillustrated(data_dir)
    if bare:
        print('story tip: no photo of a place or event yet in', ', '.join(bare), '(see engine/find_photos.py)')
    for p in problems:
        print('story:', p)
    print(f'story check: {len(problems)} problem(s)' if problems else 'story check: ok')
    sys.exit(1 if problems else 0)
