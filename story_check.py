#!/usr/bin/env python3
"""Fail when a written Family Story chapter drifts back into a list of names.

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
FULL_DATE = re.compile(r'\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b')
ABBR = re.compile(r'\b(?:St|Sr|Jr|Mr|Mrs|Dr|S|W|U)\.')


def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if not unicodedata.combining(c)).lower()


def load_names(people):
    """Full names, so that a name typed without a link still counts."""
    names = {}
    for p in people:
        parts = re.sub(r'\([^)]*\)|"[^"]*"', ' ', p.get('name') or '').split()
        if len(parts) > 1:
            names[fold(f'{parts[0]} {parts[-1]}')] = p['id']
    return names


def people_in(text, names):
    found = {m.group(1) for m in LINK.finditer(text)}
    rest = fold(LINK.sub(' ', text))
    found |= {pid for n, pid in names.items() if re.search(rf'\b{re.escape(n)}\b', rest)}
    return found


def plain(text):
    return NOTE.sub('', LINK.sub(lambda m: m.group(2), text))


def sentences(text):
    text = ABBR.sub(lambda m: m.group(0)[:-1] + '\u0001', NOTE.sub('', text))
    return [s for s in re.split(r'(?<=[.!?])["”»]?\s+', text) if s]


def load(data_dir, name, default):
    path = data_dir / name
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def check_photo(data_dir, photo, where):
    """A chapter photo needs its file, a credit, a short caption and, unless it is a family photo, a source."""
    errors = []
    if not (data_dir / str(photo.get('url', ''))).is_file():
        errors.append(f'{where}: photo file is missing')
    own = str(photo.get('url', '')).startswith('documents/family_photos/')
    if not photo.get('credit') or not (own or str(photo.get('source', '')).startswith('https://')):
        errors.append(f'{where}: photo needs a credit and, unless it is your own family photo, a source link')
    for lang in ('en', 'es'):
        text = (photo.get('caption') or {}).get(lang, '')
        if not text or len(text) > CAPTION_CHARS:
            errors.append(f'{where}: {lang} photo caption must be 1 to {CAPTION_CHARS} characters')
    return errors


def unillustrated(data_dir):
    """Chapters with no photo of a place or event yet. A reminder, not a failure."""
    return [ch['id'] for ch in load(data_dir, 'stories.json', {}).get('chapters', [])
            if not any(b.get('type') == 'scene' for b in ch.get('blocks', []))]


def check(data_dir):
    data = load(data_dir, 'stories.json', {})
    people = load(data_dir, 'people.json', [])
    sources = load(data_dir, 'sources.json', {})
    living = {p['id'] for p in people if p.get('living')}
    names = load_names(people)
    sys.path.insert(0, str(ENGINE))
    from privacy_rules import is_private_site_source
    hidden = {k for k, v in sources.items() if is_private_site_source(k, v.get('title', ''))}
    errors = []
    for ch in data.get('chapters', []):
        cid, everyone, words = ch['id'], set(), 0
        for i, b in enumerate(ch.get('blocks', [])):
            for lang, text in (b.get('caption') or {}).items():
                if b.get('type') == 'crop' and len(text) > CAPTION_CHARS:
                    errors.append(f'{cid} block {i}: {lang} caption is {len(text)} characters (limit {CAPTION_CHARS})')
            if b.get('type') == 'scene':
                errors += check_photo(data_dir, b, f'{cid} block {i}')
                scenes = sum(1 for x in ch.get('blocks', [])[:i + 1] if x.get('type') == 'scene')
                if scenes == SCENES + 1:
                    errors.append(f'{cid}: more than {SCENES} photos of places or events')
            if b.get('type') not in ('p', 'quote'):
                continue
            en, es, where = b.get('en', ''), b.get('es', ''), f'{cid} block {i}'
            if not es:
                errors.append(f'{where}: missing Spanish')
                continue
            for rx, label in ((LINK, 'links'), (NOTE, 'footnotes')):
                key = lambda t: sorted({m.group(1) for m in rx.finditer(t)})
                if key(en) != key(es):
                    errors.append(f'{where}: English and Spanish {label} differ')
            for sid in NOTE.findall(en):
                if sid not in ch.get('sources', []):
                    errors.append(f'{where}: footnote {sid} is not in the chapter sources')
                if sid not in sources or sid in hidden:
                    errors.append(f'{where}: footnote {sid} is not shown on the site')
            who, n = people_in(en, names), len(plain(en).split())
            everyone |= who
            words += n
            if n > PARA_WORDS:
                errors.append(f'{where}: {n} words in one paragraph (limit {PARA_WORDS})')
            if len(who) > PARA_PEOPLE:
                errors.append(f'{where}: {len(who)} named people in one paragraph (limit {PARA_PEOPLE})')
            if who & living and FULL_DATE.search(plain(en)):
                errors.append(f'{where}: exact date in a paragraph that names a living person')
            for s in sentences(en):
                shown = plain(s)[:60]
                if len(people_in(s, names)) > SENT_PEOPLE:
                    errors.append(f'{where}: more than {SENT_PEOPLE} people in "{shown}…"')
                if len(YEAR.findall(plain(s))) > SENT_YEARS:
                    errors.append(f'{where}: more than {SENT_YEARS} years in "{shown}…"')
        if words > CHAPTER_WORDS:
            errors.append(f'{cid}: {words} words (limit {CHAPTER_WORDS})')
        if len(everyone) > CHAPTER_PEOPLE:
            errors.append(f'{cid}: {len(everyone)} named people (limit {CHAPTER_PEOPLE})')
    for town, v in (load(data_dir, 'site_rules.json', {}).get('place_context') or {}).items():
        if isinstance(v, dict) and 'photo' in v:
            errors += check_photo(data_dir, v['photo'] or {}, f'place_context {town} photo')
    crossing = load(data_dir, 'site_rules.json', {}).get('crossing_note') or {}
    if 'photo' in crossing:
        errors += check_photo(data_dir, crossing['photo'] or {}, 'crossing_note photo')
    # Hand-written service moments that generated chapters quote verbatim
    for p in people:
        for c in p.get('careers') or []:
            story = c.get('story')
            if not story:
                continue
            where = f"{p['id']} career story"
            en, es = story.get('en', ''), story.get('es', '')
            if not en or not es:
                errors.append(f'{where}: needs both English and Spanish')
            if p.get('living'):
                errors.append(f'{where}: stories are for people who have died')
            if sorted(m.group(1) for m in LINK.finditer(en)) != sorted(m.group(1) for m in LINK.finditer(es)):
                errors.append(f'{where}: English and Spanish links differ')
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
