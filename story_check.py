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
# Soft cast-budget & book-pacing targets (advisory story_tips, non-breaking)
CHAPTER_PEOPLE_TIP = 5
CHAPTER_DECEASED_TIP = 4
MIN_WORDS_PER_PERSON = 55
BOOK_AVG_PEOPLE_TIP = 4.5
BOOK_CROWDED_SHARE_TIP = 0.25
BOOK_UNIQUE_PER_CH_TIP = 3.5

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
                else:
                    for pi, pt in enumerate(pts):
                        if not isinstance(pt, dict) or not str(pt.get('label') or '').strip():
                            errors.append(f'{where}: map point {pi} missing label')
                            continue
                        lat, lon = pt.get('lat'), pt.get('lon')
                        if not isinstance(lat, (int, float)) or isinstance(lat, bool) or not (-90 <= lat <= 90):
                            errors.append(f'{where}: map point {pt.get("label")!r} invalid lat {lat!r}')
                        if not isinstance(lon, (int, float)) or isinstance(lon, bool) or not (-180 <= lon <= 180):
                            errors.append(f'{where}: map point {pt.get("label")!r} invalid lon {lon!r}')
            elif btype == 'scene':
                errors += check_photo(data_dir, b, where, req_langs=req_langs)
                scenes = sum(1 for x in ch.get('blocks', [])[:i + 1] if x.get('type') == 'scene')
                if scenes == SCENES + 1:
                    errors.append(f'{cid}: more than {SCENES} photos of places or events')
            elif btype == 'wipe':
                kid_photos = {str(p.get('photo') or '').strip() for p in people if p.get('id') in children and p.get('photo')}
                for side in ('before', 'after'):
                    su = str(b.get(side) or '').strip()
                    if not su or not (data_dir / su).is_file():
                        errors.append(f'{where}: wipe {side} file is missing ({su!r})')
                    elif su in kid_photos:
                        errors.append(f'{where}: wipe {side} leaks child photo ({su!r})')
                for lbl_k in ('before_label', 'after_label', 'caption'):
                    val = b.get(lbl_k) or {}
                    if isinstance(val, dict):
                        for lang in req_langs:
                            txt = (val.get(lang) or '').strip()
                            if lbl_k == 'caption' and not txt:
                                errors.append(f'{where}: wipe caption.{lang} is required')
                            if txt:
                                check_pii(txt, f'{where} {lbl_k}.{lang}')
                    elif lbl_k == 'caption':
                        errors.append(f'{where}: wipe caption must be a bilingual/localized dict')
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
                if 'cue' in ab:
                    errors.append(f'place_context {town}: "cue" must be a sibling of "about", not nested inside "about"')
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


_SEED_SRC_ID_RE = re.compile(r'^(?:src_)?(?:user_seed|initial_seed|family_seed)$', re.I)
_SEED_SRC_TITLE_RE = re.compile(r'\b(?:user[- ]provided|initial seed|family input|seed input)\b', re.I)
_ARCHIVE_HINT_RE = re.compile(
    r'\b(?:census|register|archive|obituary|certificate|directory|gazette|manifest|petition|record|index|newspaper|burial|baptism|marriage|birth|death|will|probate|dossier|military|passenger|parish)\b',
    re.I,
)
_ORAL_CUE_RE = re.compile(
    r'\b(?:family says|family recalls|family remembers|family memory|family lore|remembers|remember|recalls|recalled|recounted|according to|by family|from [^.,;]{1,25} letters|recuerda|cuenta|según la familia)\b',
    re.I,
)
_CLICHE_RE = re.compile(
    r'\b(?:measured in quiet|quiet service|testament to|indelible mark|tapestry of|woven into|legacy of|steel spine|fixture of|carrying a piece of|settled into a different rhythm|alongside (?:his|her|their) memories|a (?:man|woman|grandmother|grandfather) who knew how to|still reaches .{1,30}generation|lived until (?:19|20)\d\d)\b',
    re.I,
)
_ROLE_JARGON_RE = re.compile(r'\b(?:informant|subject|seed|proband)\b', re.I)
_RECORD_FORWARD_RE = re.compile(
    r'\b(?:the (?:\d{4} )?(?:census|directory|manifest|obituary|register|list)|census records)\s+(?:records|lists|shows|notes)\b',
    re.I,
)


def normalize_write_stories(site):
    """Return normalized write_stories mode: 'sample' (default), 'full', or 'off'."""
    raw = (site or {}).get('write_stories', 'sample')
    if raw is True or str(raw).strip().lower() in ('full', 'all', 'true'):
        return 'full'
    if raw is False or str(raw).strip().lower() in ('off', 'none', 'false'):
        return 'off'
    return 'sample'


def _is_verified_source(sid, src):
    """Return True if a source entry represents researched/cited evidence rather than a bare user-seed stub."""
    if not isinstance(src, dict):
        return False
    title = str(src.get('title') or '').strip()
    if src.get('url') or src.get('local_file'):
        return True
    if src.get('type') == 'oral_testimony' and src.get('informant'):
        return True
    if _SEED_SRC_ID_RE.match(str(sid)) or _SEED_SRC_TITLE_RE.search(title):
        return False
    # Without URL, local scan, or named oral informant, require a dated or archival citation title.
    return bool(title and (YEAR.search(title) or _ARCHIVE_HINT_RE.search(title)))


def story_tips(data_dir):
    """Return non-fatal literary, grounding, cast-budget, and book-pacing tips for stories.json."""
    sys.path.insert(0, str(ENGINE))
    from privacy_rules import is_living_privacy, load_site_and_rules

    data_dir = Path(data_dir).resolve()
    data = load(data_dir, 'stories.json', {})
    people = load(data_dir, 'people.json', [])
    sources = load(data_dir, 'sources.json', {})
    _site, rules = load_site_and_rules(data_dir)
    by_id = {p['id']: p for p in people if isinstance(p, dict) and p.get('id')}
    living = {p['id'] for p in people if isinstance(p, dict) and p.get('id') and is_living_privacy(p, rules)}
    names = load_names(people)
    name_index = _build_name_index(names)
    tips = []
    chapters = [ch for ch in (data.get('chapters') or []) if isinstance(ch, dict) and ch.get('id')]
    ch_cast_stats = []
    book_unique_cast = set()

    for ch in chapters:
        cid = ch['id']
        blocks = ch.get('blocks') or []
        en_paras = [str(b.get('en') or '') for b in blocks if isinstance(b, dict) and b.get('type') == 'p']
        full_en = '\n'.join(en_paras)
        cited_sids = set(ch.get('sources') or [])
        for m in NOTE.finditer(full_en):
            cited_sids.add(m.group(1))
        linked_pids = _chapter_pids(ch, by_id)
        named_all = people_in(full_en, names, name_index)
        named_dec = named_all - living
        ch_words = len(plain(full_en).split())
        ch_cast_stats.append((len(named_dec), len(named_all)))
        book_unique_cast |= named_all

        # 0. Per-chapter cast budget & anti-roll-call density floor
        if len(named_dec) > CHAPTER_DECEASED_TIP or len(named_all) > CHAPTER_PEOPLE_TIP:
            tips.append(
                f'{cid}: names {len(named_all)} people ({len(named_dec)} deceased) — aim for 1–3 focal ancestors (+1–2 living anchors); leave collaterals on the tree or split into two chapters'
            )
        if len(named_all) >= 4 and ch_words > 0:
            wpp = ch_words / len(named_all)
            if wpp < MIN_WORDS_PER_PERSON:
                tips.append(
                    f'{cid}: only {round(wpp)} words per named person ({ch_words} words / {len(named_all)} people) — under {MIN_WORDS_PER_PERSON} reads like a roll call; cut names or deepen scenes'
                )

        # 1. Anachronistic footnote year (sentence mentions year > latest co-cited source year)
        for p_txt in en_paras:
            marked = re.sub(
                r'([.!?](?:["”»]|\[\^[A-Za-z0-9_-]+\])*)\s+',
                r'\1\n',
                ABBR.sub(lambda m: m.group(0)[:-1] + '\u0001', p_txt),
            )
            raw_sents = [s for s in marked.splitlines() if s.strip()]
            for sent in raw_sents:
                s_notes = [m.group(1) for m in NOTE.finditer(sent)]
                if not s_notes:
                    continue
                s_years = [int(y) for y in YEAR.findall(plain(sent))]
                max_y = max(s_years) if s_years else None
                dated_sids = []
                for sid in s_notes:
                    src = sources.get(sid) or {}
                    if src and not _is_verified_source(sid, src):
                        tips.append(f'{cid}: footnote [^{sid}] cites a bare seed/unverified source — use a verified record or named oral_testimony')
                    title = str(src.get('title') or '')
                    src_years = [int(y) for y in YEAR.findall(title)]
                    if src_years:
                        dated_sids.append((sid, max(src_years)))
                if max_y is not None and dated_sids:
                    best_sid, best_y = max(dated_sids, key=lambda x: x[1])
                    if max_y > best_y:
                        tips.append(
                            f'{cid}: footnote [^{best_sid}] ({best_y}) cited on sentence mentioning {max_y} — verify source date matches claim'
                        )

        # 2. Oral testimony attribution (missing OR over-repeated)
        has_oral = any((sources.get(sid) or {}).get('type') == 'oral_testimony' for sid in cited_sids)
        oral_hits = len(_ORAL_CUE_RE.findall(plain(full_en)))
        if has_oral and oral_hits == 0:
            tips.append(f'{cid}: cites oral_testimony without attribution wording (e.g. "his son recalls", "the family says")')
        elif oral_hits >= 3:
            tips.append(f'{cid}: repeats oral-attribution cues {oral_hits} times — 1–2 light cues per chapter reads more naturally')

        # 2b. Verbatim notes or career summary pasting (>= 12 consecutive words copied verbatim)
        p_words = WORD.findall(fold(plain(full_en)))
        if len(p_words) >= 12:
            for pid in sorted(linked_pids):
                p_obj = by_id.get(pid) or {}
                src_texts = [('notes', str(p_obj.get('notes') or ''))]
                for c in p_obj.get('careers') or []:
                    if isinstance(c, dict) and c.get('summary'):
                        src_texts.append(('careers.summary', str(c['summary'])))
                for field_lbl, raw_src in src_texts:
                    n_words = WORD.findall(fold(raw_src))
                    if len(n_words) < 12:
                        continue
                    note_ngrams = {tuple(n_words[j:j + 12]) for j in range(len(n_words) - 11)}
                    if any(tuple(p_words[j:j + 12]) in note_ngrams for j in range(len(p_words) - 11)):
                        tips.append(f'{cid}: shares 12+ consecutive words verbatim with {pid} {field_lbl} — reshape into fresh narrative prose')
                        break

        # 2c. Closing-paragraph phrase echo (4+ consecutive words repeated from previous paragraph)
        if len(en_paras) >= 2:
            prev_w = WORD.findall(fold(plain(en_paras[-2])))
            last_w = WORD.findall(fold(plain(en_paras[-1])))
            if len(prev_w) >= 4 and len(last_w) >= 4:
                prev_ng = {tuple(prev_w[j:j + 4]) for j in range(len(prev_w) - 3)}
                echo = next((' '.join(last_w[j:j + 4]) for j in range(len(last_w) - 3) if tuple(last_w[j:j + 4]) in prev_ng), None)
                if echo:
                    tips.append(f'{cid}: closing paragraph echoes {echo!r} from the previous paragraph — give the ending a fresh image')

        # 2d. Archival jargon in tree_roles
        for rpid, rval in (ch.get('tree_roles') or {}).items():
            if isinstance(rval, dict) and _ROLE_JARGON_RE.search(str(rval.get('en') or '')):
                tips.append(f'{cid}: tree_roles[{rpid}] uses archival jargon ({rval.get("en")!r}) — keep family-facing')

        # 2e. Excessive repetition of a single footnote in one short chapter
        fn_counts = {}
        for m in NOTE.finditer(full_en):
            fn_counts[m.group(1)] = fn_counts.get(m.group(1), 0) + 1
        for sid, cnt in sorted(fn_counts.items()):
            if cnt >= 6:
                tips.append(f'{cid}: footnote [^{sid}] repeated {cnt} times — group citations per paragraph/claim cluster to reduce clutter')

        # 3. Unused native_name scripts
        for pid in sorted(linked_pids):
            nn = (by_id.get(pid) or {}).get('native_name')
            nn_txt = nn.get('text', '') if isinstance(nn, dict) else (nn if isinstance(nn, str) else '')
            nn_txt = str(nn_txt).strip()
            if nn_txt and nn_txt not in full_en:
                tips.append(f'{cid}: {pid} has native_name "{nn_txt}" in people.json — consider surfacing it in the chapter')

        # 4. Stock AI clichés / flat tombstone lines
        cm = _CLICHE_RE.search(plain(full_en))
        if cm:
            tips.append(f'{cid}: cliché or flat tombstone phrase {cm.group(0)!r} — replace with a concrete grounded image')

        # 5. Missing interactive richness
        if not ch.get('ask_prompt'):
            tips.append(f'{cid}: missing curiosity-driven ask_prompt')
        if not ch.get('tree'):
            tips.append(f'{cid}: missing tree: true mini-tree')
        has_map = any(isinstance(b, dict) and b.get('type') == 'map' for b in blocks)
        has_mig = any(
            (by_id.get(pid) or {}).get('migrations')
            or (
                _norm_town((by_id.get(pid) or {}).get('birthplace'))
                and _norm_town((by_id.get(pid) or {}).get('deathplace') or (by_id.get(pid) or {}).get('buried'))
                and _norm_town((by_id.get(pid) or {}).get('birthplace'))
                != _norm_town((by_id.get(pid) or {}).get('deathplace') or (by_id.get(pid) or {}).get('buried'))
            )
            for pid in linked_pids
        )
        if has_mig and not has_map:
            tips.append(f'{cid}: linked ancestors moved between places but chapter has no route map block')

    # 6. Timeline card craft checks (keep records behind the story, not record-forward)
    for ti_idx, ti in enumerate(data.get('timeline') or []):
        if not isinstance(ti, dict):
            continue
        tb = str((ti.get('body') or {}).get('en') or '')
        rm = _RECORD_FORWARD_RE.search(tb)
        if rm:
            tips.append(f'timeline[{ti_idx}]: record-forward wording {rm.group(0)!r} — tell what happened rather than what the register lists')

    # 7. Book-wide cast pacing (only when a book has 4+ chapters)
    n_ch = len(chapters)
    if n_ch >= 4:
        avg_ppl = sum(tot for _, tot in ch_cast_stats) / n_ch
        crowded = sum(1 for dec, tot in ch_cast_stats if dec > CHAPTER_DECEASED_TIP or tot > CHAPTER_PEOPLE_TIP)
        if avg_ppl > BOOK_AVG_PEOPLE_TIP:
            tips.append(
                f'book pacing: avg {avg_ppl:.1f} named people/chapter across {n_ch} chapters (target <= {BOOK_AVG_PEOPLE_TIP}) — readers suffer cast fatigue over long books'
            )
        if crowded / n_ch > BOOK_CROWDED_SHARE_TIP:
            tips.append(
                f'book pacing: {crowded}/{n_ch} chapters exceed {CHAPTER_PEOPLE_TIP} named people ({CHAPTER_DECEASED_TIP} deceased) — trim collaterals or split crowded branches'
            )
        if n_ch >= 6 and (len(book_unique_cast) / n_ch) > BOOK_UNIQUE_PER_CH_TIP:
            tips.append(
                f'book pacing: {len(book_unique_cast)} unique named people across {n_ch} chapters ({len(book_unique_cast)/n_ch:.1f}/ch, target <= {BOOK_UNIQUE_PER_CH_TIP}) — leave more collaterals on the tree and reuse familiar living anchors'
            )
        if n_ch >= 10 and not (data.get('parts') or []):
            tips.append(
                f'book pacing: {n_ch} chapters without parts[] — group into 3–5 chapter parts so readers can reset between family branches'
            )

    return tips


def _norm_town(place):
    if not place:
        return ''
    return fold(str(place).split(',')[0].strip())


def _chapter_pids(ch, by_id):
    pids = set()
    bp = ch.get('branch_person')
    if bp and bp in by_id:
        pids.add(bp)
    for b in ch.get('blocks') or []:
        if b.get('type') == 'p':
            for lang in ('en', 'es'):
                for m in LINK.finditer(str(b.get(lang) or '')):
                    if m.group(1) in by_id:
                        pids.add(m.group(1))
    return pids


def readiness(data_dir):
    """Assess whether each family branch has enough researched material for a compelling written chapter."""
    sys.path.insert(0, str(ENGINE))
    from privacy_rules import (
        is_child_person,
        is_living_privacy,
        is_private_site_source,
        load_site_and_rules,
    )

    data_dir = Path(data_dir).resolve()
    people = load(data_dir, 'people.json', [])
    sources = load(data_dir, 'sources.json', {})
    stories = load(data_dir, 'stories.json', {})
    site, rules = load_site_and_rules(data_dir)

    mode = normalize_write_stories(site)
    by_id = {p['id']: p for p in people if isinstance(p, dict) and p.get('id')}
    living = {p['id'] for p in people if isinstance(p, dict) and p.get('id') and is_living_privacy(p, rules)}
    children = {p['id'] for p in people if isinstance(p, dict) and p.get('id') and is_child_person(p)}
    hidden = {k for k, v in sources.items() if isinstance(v, dict) and is_private_site_source(k, v.get('title', ''), rules)}
    place_ctx = rules.get('place_context') or {}
    place_photo_keys = {fold(k) for k, v in place_ctx.items() if isinstance(v, dict) and (v.get('photo') or {}).get('url')}

    chapters = [ch for ch in (stories.get('chapters') or []) if isinstance(ch, dict) and ch.get('id')]
    ch_pids = [(ch, _chapter_pids(ch, by_id)) for ch in chapters]

    def up(start_id):
        seen = {start_id: 0}
        q = [start_id]
        i = 0
        while i < len(q):
            cur = q[i]
            i += 1
            d = seen[cur]
            for par in (by_id.get(cur) or {}).get('parents') or []:
                pid = par.get('id') if isinstance(par, dict) else par
                if pid in by_id and pid not in seen:
                    seen[pid] = d + 1
                    q.append(pid)
        return seen

    # Pick primary viewer(s): site.json root_ids, else lowest-gen non-child person
    roots = [rid for rid in (site.get('root_ids') or []) if rid in by_id and rid not in children]
    if not roots:
        non_kids = [p for p in people if isinstance(p, dict) and p.get('id') and p['id'] not in children]
        non_kids.sort(key=lambda p: (p.get('gen', 99), p['id']))
        if non_kids:
            roots = [non_kids[0]['id']]

    # Mirror buildPersonalChapters: collect grandparents (falling back to parents) of root(s)
    branch_roots = []
    for rid in roots:
        for par in (by_id[rid].get('parents') or []):
            pid = par.get('id') if isinstance(par, dict) else par
            if pid not in by_id:
                continue
            gps = [
                (g.get('id') if isinstance(g, dict) else g)
                for g in (by_id[pid].get('parents') or [])
            ]
            gps = [g for g in gps if g in by_id]
            if gps:
                for g in gps:
                    if g not in branch_roots:
                        branch_roots.append(g)
            elif pid not in branch_roots:
                branch_roots.append(pid)

    # Fallback for flat/partial trees without parent links from root
    if not branch_roots:
        for p in people:
            if isinstance(p, dict) and p.get('id') and p['id'] not in living and p['id'] not in children:
                branch_roots.append(p['id'])
        branch_roots = branch_roots[:4]

    branches = []
    for br_id in branch_roots:
        br_anc = up(br_id)
        deceased = [by_id[pid] for pid in br_anc if pid not in living and pid not in children]
        dec_ids = {p['id'] for p in deceased}

        # Check if already covered by an existing hand-written chapter
        covered_by = None
        for ch, pids in ch_pids:
            bp = ch.get('branch_person')
            roles = ch.get('tree_roles') or {}
            if (
                (bp and bp in br_anc)
                or len(pids & set(br_anc.keys())) >= 2
                or (len(br_anc) == 1 and br_id in roles)
            ):
                covered_by = ch['id']
                break

        verified_srcs = set()
        has_bio = False
        has_migration = False
        has_life_detail = False
        has_media = False
        gens = set()

        for p in deceased:
            if p.get('gen') is not None:
                gens.add(p['gen'])
            for sid in p.get('sources') or []:
                if sid in sources and sid not in hidden and _is_verified_source(sid, sources[sid]):
                    verified_srcs.add(sid)
                    if sources[sid].get('local_file'):
                        has_media = True
            notes = str(p.get('notes') or '').strip()
            if len(notes) >= 80:
                has_bio = True
            if p.get('migrations'):
                has_migration = True
            else:
                bp_t = _norm_town(p.get('birthplace'))
                dp_t = _norm_town(p.get('deathplace') or p.get('buried'))
                if bp_t and dp_t and bp_t != dp_t:
                    has_migration = True
            if p.get('careers') or p.get('education') or p.get('news') or p.get('ev'):
                has_life_detail = True
            if p.get('photo'):
                has_media = True
            for pl_field in ('birthplace', 'deathplace'):
                if _norm_town(p.get(pl_field)) in place_photo_keys:
                    has_media = True

        hooks = []
        if has_bio:
            hooks.append('bio_notes')
        if has_migration:
            hooks.append('migration')
        if has_life_detail:
            hooks.append('life_detail')
        if has_media:
            hooks.append('media')
        if len(gens) >= 2 or len(deceased) >= 3:
            hooks.append('multi_gen')

        missing = []
        if len(deceased) < 2 and not (len(deceased) == 1 and len(hooks) >= 3 and len(verified_srcs) >= 2):
            missing.append('more deceased ancestors (at least 2, or 1 richly documented)')
        if len(verified_srcs) < 2:
            missing.append(f'more verified sources ({len(verified_srcs)}/2)')
        if len(hooks) < 2:
            missing.append(f'more narrative details — bio notes, migration, career/news, or photos ({len(hooks)}/2)')

        if not missing:
            status = 'ready'
        elif len(deceased) >= 1 and (len(verified_srcs) >= 1 or len(hooks) >= 1):
            status = 'almost'
        else:
            status = 'too_thin'

        score = len(hooks) * 10 + min(len(verified_srcs), 10) * 3 + min(len(deceased), 10) * 2
        native_names = []
        oral_informants = []
        career_stories = []
        migration_stops = []
        for p in deceased:
            nn = p.get('native_name')
            nn_txt = nn.get('text', '') if isinstance(nn, dict) else (nn if isinstance(nn, str) else '')
            if str(nn_txt).strip():
                native_names.append(f"{p.get('name') or p['id']} ({str(nn_txt).strip()})")
            for sid in p.get('sources') or []:
                s = sources.get(sid) or {}
                if s.get('type') == 'oral_testimony' and s.get('informant'):
                    inf = str(s['informant']).strip()
                    if inf and inf not in oral_informants:
                        oral_informants.append(inf)
            for c in p.get('careers') or []:
                if isinstance(c, dict) and (c.get('story') or {}).get('en'):
                    career_stories.append(p['id'])
            for m in p.get('migrations') or []:
                if isinstance(m, dict):
                    for k in ('from', 'to'):
                        loc = str(m.get(k) or '').strip()
                        if loc and loc not in migration_stops:
                            migration_stops.append(loc)
        branches.append({
            'id': br_id,
            'name': by_id[br_id].get('name') or br_id,
            'status': status,
            'score': score,
            'covered': bool(covered_by),
            'covered_by': covered_by,
            'deceased_count': len(deceased),
            'verified_sources': len(verified_srcs),
            'hooks': hooks,
            'missing': missing,
            'ingredients': {
                'native_names': native_names,
                'oral_informants': oral_informants,
                'career_stories': sorted(set(career_stories)),
                'migration_stops': migration_stops,
            },
        })

    branches.sort(key=lambda b: (b['covered'], b['status'] != 'ready', -b['score'], b['id']))
    ready_uncovered = [b for b in branches if b['status'] == 'ready' and not b['covered']]
    best = ready_uncovered[0] if ready_uncovered else None

    if mode == 'off':
        action = 'skip_off'
    elif mode == 'sample' and len(chapters) >= 1:
        action = 'sample_done'
    elif mode == 'sample' and best:
        action = 'write_sample'
    elif mode == 'full' and best:
        action = 'write_more'
    elif mode == 'full' and branches and all(b['covered'] for b in branches):
        action = 'all_covered'
    else:
        action = 'need_more_research'

    return {
        'write_stories': mode,
        'written_chapters': len(chapters),
        'recommended_action': action,
        'best_branch': best['id'] if best else None,
        'ready_count': len(ready_uncovered),
        'branches': branches,
    }


def _format_readiness(rep):
    lines = [
        f"story readiness: mode={rep['write_stories']} · written={rep['written_chapters']} · action={rep['recommended_action']}"
    ]
    if rep['recommended_action'] == 'write_sample' and rep['best_branch']:
        b = next(x for x in rep['branches'] if x['id'] == rep['best_branch'])
        lines.append(
            f"  -> Ready for 1 standout sample chapter: {b['name']} ({b['id']}) "
            f"[{b['deceased_count']} deceased, {b['verified_sources']} verified sources, hooks: {', '.join(b['hooks'])}]"
        )
        ing = b.get('ingredients') or {}
        ing_parts = []
        if ing.get('native_names'):
            ing_parts.append(f"native_names={'; '.join(ing['native_names'])}")
        if ing.get('oral_informants'):
            ing_parts.append(f"oral_testimony_by={', '.join(ing['oral_informants'])}")
        if ing.get('career_stories'):
            ing_parts.append(f"careers.story={','.join(ing['career_stories'])}")
        if ing.get('migration_stops'):
            ing_parts.append(f"route={' -> '.join(ing['migration_stops'])}")
        if ing_parts:
            lines.append('     story ingredients: ' + ' | '.join(ing_parts))
    elif rep['recommended_action'] == 'sample_done':
        more = rep['ready_count']
        lines.append(
            f"  -> Sample chapter already written ({rep['written_chapters']}). "
            + (
                f"{more} more branch(es) are ready — set \"write_stories\": \"full\" in site.json when the user wants more."
                if more
                else 'No additional branches are ready yet.'
            )
        )
    elif rep['recommended_action'] == 'write_more' and rep['best_branch']:
        b = next(x for x in rep['branches'] if x['id'] == rep['best_branch'])
        lines.append(
            f"  -> Next ready branch ({rep['ready_count']} remaining): {b['name']} ({b['id']}) "
            f"[{b['deceased_count']} deceased, {b['verified_sources']} verified sources, hooks: {', '.join(b['hooks'])}]"
        )
    elif rep['recommended_action'] == 'need_more_research':
        lines.append('  -> No branch has enough verified material yet; skip stories.json until more research is added.')
    elif rep['recommended_action'] == 'skip_off':
        lines.append('  -> write_stories is off in site.json.')
    elif rep['recommended_action'] == 'all_covered':
        lines.append('  -> All direct branches already have written chapters.')

    for b in rep['branches']:
        tag = f"covered:{b['covered_by']}" if b['covered'] else b['status']
        detail = f"hooks={','.join(b['hooks']) or 'none'}"
        if b['missing'] and not b['covered']:
            detail += f" · needs: {'; '.join(b['missing'])}"
        lines.append(
            f"  - [{tag:8s}] {b['name']} ({b['id']}): "
            f"{b['deceased_count']} deceased, {b['verified_sources']} sources, {detail}"
        )
    return '\n'.join(lines)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data', default='.', type=Path)
    ap.add_argument('--readiness', action='store_true', help='Assess which family branches have enough research for a written chapter')
    ap.add_argument('--json', action='store_true', help='Output readiness report as JSON (use with --readiness)')
    args = ap.parse_args()
    data_dir = args.data.resolve()
    if args.readiness:
        rep = readiness(data_dir)
        print(json.dumps(rep, ensure_ascii=False, indent=2) if args.json else _format_readiness(rep))
        sys.exit(0)
    problems = check(data_dir)
    bare = unillustrated(data_dir)
    if bare:
        print('story tip: no photo of a place or event yet in', ', '.join(bare), '(see engine/find_photos.py)')
    for tip in story_tips(data_dir):
        print('story tip:', tip)
    for p in problems:
        print('story:', p)
    print(f'story check: {len(problems)} problem(s)' if problems else 'story check: ok')
    sys.exit(1 if problems else 0)
