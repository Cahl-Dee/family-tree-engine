"""Run after the Vercel build command: the deployed page must open cleanly and hold no child photos."""
import argparse
import json
import pathlib
import re
import sys
from playwright.sync_api import sync_playwright

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from privacy_rules import build_city_leak_re, is_child_person, load_site_and_rules

_MON = r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
_DOB_RE = re.compile(rf'\b(?:\d{{1,2}}\s+{_MON}\b|{_MON}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b|(?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])[/-](?:19|20)\d{{2}})\b', re.I)
_US_CITY_RE = re.compile(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*(?:NY|CT|CA|NJ|IL|MA|FL|TX|New York|Connecticut|California|New Jersey|Illinois)\b')


def _open_profile(page, pid):
    page.evaluate("p => go('tree', p)", pid)
    page.wait_for_selector('#panel.on')


def _close_panel(page):
    if page.evaluate("() => document.getElementById('panel').classList.contains('on')"):
        page.click('#panel #x')
        page.wait_for_function("!document.getElementById('panel').classList.contains('on')")


def _set_lang(page, code):
    page.click('#mebtn')
    page.wait_for_selector('#mepop.on')
    page.click(f'#opt-lang button[data-lang="{code}"]')
    page.keyboard.press('Escape')
    page.wait_for_function("!document.getElementById('mepop').classList.contains('on')")


def main():
    parser = argparse.ArgumentParser(description="Playwright smoke test for built family-tree site.")
    parser.add_argument("--data", default=".", help="Directory containing people.json and optional site.json")
    parser.add_argument("--public", default="public", help="Built public/ directory to test")
    parser.add_argument("--child-photos", default="child_photos.txt", help="Path to child_photos.txt")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data)
    public = pathlib.Path(args.public)
    child_list = pathlib.Path(args.child_photos)
    site, rules = load_site_and_rules(data_dir)
    city_leak_re = build_city_leak_re(rules)
    people = json.loads((data_dir / "people.json").read_text(encoding="utf-8"))

    child_id = next((p["id"] for p in people if is_child_person(p)), None)
    ask_profile_id = next((rid for rid in (site.get("root_ids") or []) if any(p["id"] == rid and not is_child_person(p) for p in people)), None)
    if not ask_profile_id:
        ask_profile_id = next((p["id"] for p in people if not is_child_person(p)), people[0]["id"])

    problems = []
    if child_list.exists():
        problems = [
            f'child photo still in the deploy: {f}'
            for f in child_list.read_text(encoding='utf-8').split() if (public / f).exists()
        ]

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (1280, 390):
            vp_h = 667 if width == 390 else 800
            page = browser.new_page(viewport={'width': width, 'height': vp_h})
            page.on('pageerror', lambda e: problems.append(f'page error: {e}'))
            url = (public / 'index.html').resolve().as_uri()
            page.goto(f'{url}#tree')
            # 0. Welcome modal: opens on first visit, fits without scrolling (EN & ES), persists dismissal
            if page.evaluate("() => Boolean(typeof D !== 'undefined' && D.W)"):
                page.wait_for_selector('#welcome.on')
                for lc in ('en', 'es'):
                    page.click(f'#welcome-box .w-lang button[data-lang="{lc}"]')
                    overflow = page.evaluate("() => { const b = document.getElementById('welcome-box'); return b.scrollHeight - b.clientHeight; }")
                    if overflow > 1:
                        problems.append(f'welcome modal scrolled ({overflow}px overflow) in {lc} at {width}x{vp_h}')
                es_text = page.locator('#welcome-box').inner_text()
                if 'the site administrator' in es_text or 'the site maintainer' in es_text:
                    problems.append(f'welcome modal leaked English admin_name in Spanish at width {width}')
                page.click('#welcome-box .w-lang button[data-lang="en"]')
                page.click('#welcome-cta')
                page.wait_for_function("!document.getElementById('welcome').classList.contains('on')")
                page.reload()
                if page.evaluate("() => document.getElementById('welcome').classList.contains('on')"):
                    problems.append(f'welcome modal reopened after dismissal at width {width}')
            for tab in ('tree', 'records', 'timeline', 'places', 'overview'):
                page.goto(f'{url}#{tab}')
                if not page.is_visible(f'#v-{tab}'):
                    problems.append(f'{tab} tab did not open at width {width}')
            page.click('#mebtn')
            page.click('#me-priv')
            if not page.is_visible('#priv'):
                problems.append('data privacy dialog did not open')
            page.keyboard.press('Escape')
            page.click('#askbtn')
            if not page.is_visible('#ask-in'):
                problems.append('Ask panel did not open')
            page.click('#ask-x')
            page.wait_for_function("!document.getElementById('askpanel').classList.contains('on')")

            # 1. under13 profile check
            if child_id and page.evaluate("id => Boolean(typeof N !== 'undefined' && N[id])", child_id):
                _open_profile(page, child_id)
                panel_text = page.locator('#panel').inner_text()
                for heading in ('Career & Work', 'Carrera y trabajo', 'In the News', 'En las noticias'):
                    if heading in panel_text:
                        problems.append(f'under13 {child_id} leaked heading {heading!r} at width {width}')
                if page.locator('#panel .career-card, #panel .news-card').count():
                    problems.append(f'under13 {child_id} rendered career/news card at width {width}')
                if page.locator('#panel .facts').count():
                    problems.append(f'under13 {child_id} rendered .facts rows at width {width}')

            # 2. living profile with careers/news (when present in N)
            living_info = page.evaluate(
                "() => { const id = Object.keys(N).find(k => N[k].lv && ((N[k].cr && N[k].cr.length) || (N[k].nw && N[k].nw.length)));"
                " return id ? {id, cr: (N[id].cr || []).length, nw: (N[id].nw || []).length} : null; }"
            )
            if living_info:
                _open_profile(page, living_info['id'])
                if not page.locator('#panel [data-privacy]').count():
                    problems.append(f"living {living_info['id']} missing inline data privacy link at width {width}")
                else:
                    page.click('#panel [data-privacy]')
                    if not page.is_visible('#priv'):
                        problems.append(f"living {living_info['id']} inline data privacy link did not open dialog at width {width}")
                    page.keyboard.press('Escape')
                    page.wait_for_function("!document.getElementById('priv').classList.contains('on')")
                if living_info['cr'] and page.locator('#panel .career-card').count() != living_info['cr']:
                    problems.append(f"living {living_info['id']} career card count mismatch at width {width}")
                if living_info['nw'] and page.locator('#panel .news-card').count() != living_info['nw']:
                    problems.append(f"living {living_info['id']} news card count mismatch at width {width}")
                if living_info['cr'] and not page.locator('#panel .career-card .tag').count():
                    problems.append(f"living {living_info['id']} missing .tag on career card at width {width}")
                if living_info['nw'] and not page.locator('#panel .news-card .tag').count():
                    problems.append(f"living {living_info['id']} missing .tag on news card at width {width}")
                if living_info['cr'] and not page.locator('#panel .career-card .career-src').count():
                    problems.append(f"living {living_info['id']} missing .career-src at width {width}")
                if living_info['nw'] and not page.locator('#panel .news-card .news-src').count():
                    problems.append(f"living {living_info['id']} missing .news-src at width {width}")
                card_texts = page.evaluate(
                    "() => [...document.querySelectorAll('#panel .career-role, #panel .career-meta, #panel .career-sum, #panel .news-meta, #panel .news-title, #panel .news-sum')].map(el => el.textContent)"
                )
                for txt in card_texts:
                    if _DOB_RE.search(txt or ''):
                        problems.append(f"living {living_info['id']} leaked month/day date in card text {txt!r} at width {width}")
                    if _US_CITY_RE.search(txt or '') or (city_leak_re and city_leak_re.search(txt or '')):
                        problems.append(f"living {living_info['id']} leaked city/town in card text {txt!r} at width {width}")

            # 3. deceased profile with careers & news (EN & ES) (when present in N)
            dec_info = page.evaluate(
                "() => { const id = Object.keys(N).find(k => !N[k].lv && N[k].cr && N[k].cr.length && N[k].nw && N[k].nw.length)"
                " || Object.keys(N).find(k => !N[k].lv && ((N[k].cr && N[k].cr.length) || (N[k].nw && N[k].nw.length)));"
                " return id ? {id, cr: (N[id].cr || []).length, nw: (N[id].nw || []).length} : null; }"
            )
            if dec_info:
                _open_profile(page, dec_info['id'])
                headings_en = page.evaluate("() => [...document.querySelectorAll('#panel h3')].map(h => h.textContent)")
                if dec_info['cr']:
                    if not any('Career & Work' in h for h in headings_en):
                        problems.append(f"deceased {dec_info['id']} missing Career & Work heading at width {width}")
                    if page.locator('#panel .career-card').count() != dec_info['cr']:
                        problems.append(f"deceased {dec_info['id']} career card count mismatch at width {width}")
                    if not page.locator('#panel .career-card .tag').count():
                        problems.append(f"deceased {dec_info['id']} missing .tag on career card at width {width}")
                    if not page.locator('#panel .career-card .career-src').count():
                        problems.append(f"deceased {dec_info['id']} missing .career-src at width {width}")
                if dec_info['nw']:
                    if not any('In the News' in h for h in headings_en):
                        problems.append(f"deceased {dec_info['id']} missing In the News heading at width {width}")
                    if page.locator('#panel .news-card').count() != dec_info['nw']:
                        problems.append(f"deceased {dec_info['id']} news card count mismatch at width {width}")
                    if not page.locator('#panel .news-card .tag').count():
                        problems.append(f"deceased {dec_info['id']} missing .tag on news card at width {width}")
                    if not page.locator('#panel .news-card .news-src').count():
                        problems.append(f"deceased {dec_info['id']} missing .news-src at width {width}")
                    if page.locator('#panel a.news-card a').count():
                        problems.append(f"deceased {dec_info['id']} has nested <a> inside a.news-card at width {width}")

                _close_panel(page)
                _set_lang(page, 'es')
                _open_profile(page, dec_info['id'])
                headings_es = page.evaluate("() => [...document.querySelectorAll('#panel h3')].map(h => h.textContent)")
                tags_es = page.evaluate(
                    "() => [...document.querySelectorAll('#panel .career-card .tag, #panel .news-card .tag')].map(t => t.textContent.trim())"
                )
                if dec_info['cr'] and not any('Carrera y trabajo' in h for h in headings_es):
                    problems.append(f"deceased {dec_info['id']} missing Spanish Carrera y trabajo heading at width {width}")
                if dec_info['nw'] and not any('En las noticias' in h for h in headings_es):
                    problems.append(f"deceased {dec_info['id']} missing Spanish En las noticias heading at width {width}")
                if not any(t in ('confirmado', 'probable', 'sin confirmar') for t in tags_es):
                    problems.append(f"deceased {dec_info['id']} missing Spanish confidence tag at width {width}: {tags_es}")
                _close_panel(page)
                _set_lang(page, 'en')

            # 4. Ancestor tree button from drawer must redraw chart immediately (without refresh)
            page.goto(f'{url}#tree')
            center_id = page.evaluate(
                "() => Object.keys(N).find(k => k !== focus && N[k].pa && N[k].pa.length)"
            )
            if center_id:
                orig_focus = page.evaluate("() => focus")
                _open_profile(page, center_id)
                page.click('#panel [data-center]')
                page.wait_for_function("!document.getElementById('panel').classList.contains('on')")
                hub_id = page.evaluate("() => document.querySelector('#fang .hub')?.dataset.i || null")
                if hub_id != center_id:
                    problems.append(
                        f'Ancestor tree button did not redraw chart to {center_id!r} (hub={hub_id!r}) at width {width}'
                    )
                page.click('#home')
                page.wait_for_function(
                    "expected => document.querySelector('#fang .hub')?.dataset.i === expected",
                    arg=orig_focus,
                )

            page.goto(f'{url}#tree/{ask_profile_id}')
            page.reload()
            page.click('#panel [data-askp]')
            if not page.locator('#ask-log [data-askq]').count():
                problems.append(f'Ask from a profile did not offer questions at width {width}')
            page.close()
        browser.close()

    print('\n'.join(problems) or 'smoke test passed')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
