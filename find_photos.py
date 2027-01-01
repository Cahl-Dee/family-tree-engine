#!/usr/bin/env python3
"""Find openly licensed photos of places and events for Family Stories.

  python3 engine/find_photos.py search "Mulberry Street 1900" "Padula Certosa"
  python3 engine/find_photos.py get "File:Example.jpg" --data . --as example_street

`search` lists Wikimedia Commons results with their size and license. `get` saves a
960 px copy to documents/places/ and prints the "scene" block to paste into
stories.json. Look at the picture before using it, and write the caption yourself.
See docs/STORY_GUIDE.md.
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = 'https://commons.wikimedia.org/w/api.php?'
AGENT = {'User-Agent': 'family-tree-engine/1.0 (https://github.com/Cahl-Dee/family-tree-engine)'}
OPEN = re.compile(r'^(public domain|pd|cc0|cc by(-sa)? )', re.I)


def fetch(url):
    for wait in (0, 15, 45, 90):
        time.sleep(wait)
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60).read()
        except OSError:
            continue
        if b'"too-busy' not in body[:200] and b'search-too-busy' not in body[:300]:
            return body
    sys.exit('Wikimedia Commons is busy; try again in a few minutes.')


def query(**params):
    params.update(action='query', format='json', prop='imageinfo',
                  iiprop='url|size|extmetadata', iiurlwidth=960)
    return json.loads(fetch(API + urllib.parse.urlencode(params))).get('query', {}).get('pages', {}).values()


def meta(info, key):
    return re.sub(r'<[^>]+>', '', str(info['extmetadata'].get(key, {}).get('value', ''))).strip()


def search(terms, limit):
    for term in terms:
        print('##', term)
        pages = query(generator='search', gsrsearch=term, gsrnamespace=6, gsrlimit=limit)
        for page in sorted(pages, key=lambda p: p.get('index', 0)):
            infos = page.get('imageinfo') or []
            if not infos:
                continue
            info = infos[0]
            lic = meta(info, 'LicenseShortName')
            if OPEN.match(lic) and page['title'].lower().endswith(('.jpg', '.jpeg', '.png', '.tif')):
                print(f"{page['title']} | {info['width']}x{info['height']} | {lic} | {meta(info, 'DateTimeOriginal')[:40]}")
        time.sleep(2)


def get(title, data_dir, name):
    pages = list(query(titles=title))
    infos = (pages[0].get('imageinfo') or []) if pages else []
    if not infos:
        sys.exit(f'No Wikimedia Commons image found for: {title}')
    info = infos[0]
    lic = meta(info, 'LicenseShortName')
    if not OPEN.match(lic):
        sys.exit(f'Not an open license: {lic}')
    if not re.fullmatch(r'[a-z0-9_]+', name):
        sys.exit('--as takes lower-case letters, digits and underscores')
    path = Path('documents/places') / f'{name}.jpg'
    (data_dir / path).parent.mkdir(parents=True, exist_ok=True)
    (data_dir / path).write_bytes(fetch(info.get('thumburl') or info['url']))
    artist = meta(info, 'Artist')
    artist = 'Unknown photographer' if not artist or 'unknown' in artist.lower() else artist[:60]
    lic = 'public domain' if re.match(r'public domain|pd', lic, re.I) else lic
    credit = f'{artist} · {lic}'
    print('# stories.json scene block:')
    print(json.dumps({'type': 'scene', 'url': path.as_posix(), 'caption': {'en': '', 'es': ''},
                      'credit': credit, 'source': info['descriptionurl']}, ensure_ascii=False))
    print('# or site_rules.json place_context photo:')
    print(json.dumps({'photo': {'url': path.as_posix(), 'credit': credit, 'source': info['descriptionurl']}}, ensure_ascii=False))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('search')
    s.add_argument('terms', nargs='+')
    s.add_argument('--limit', type=int, default=15)
    g = sub.add_parser('get')
    g.add_argument('title')
    g.add_argument('--as', dest='name', required=True)
    g.add_argument('--data', default='.', type=Path)
    a = ap.parse_args()
    search(a.terms, a.limit) if a.cmd == 'search' else get(a.title, a.data.resolve(), a.name)
