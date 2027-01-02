"""Run after the Vercel build command: the deployed page must open cleanly and hold no child photos."""
import argparse
import base64
import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading
from urllib.parse import unquote
from playwright.sync_api import sync_playwright

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from privacy_rules import build_city_leak_re, is_child_person, load_site_and_rules, spanish_enabled

_MON = r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
_DOB_RE = re.compile(rf'\b(?:\d{{1,2}}\s+{_MON}\b|{_MON}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\b|(?:0?[1-9]|1[0-2])[/-](?:0?[1-9]|[12]\d|3[01])[/-](?:19|20)\d{{2}})\b', re.I)
_US_CITY_RE = re.compile(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s*(?:NY|CT|CA|NJ|IL|MA|FL|TX|New York|Connecticut|California|New Jersey|Illinois)\b')


def _visible(page, selector: str, timeout: int = 15000) -> bool:
    """Views and dialogs open on the next frame, so wait briefly instead of checking at once."""
    try:
        page.wait_for_selector(selector, state='visible', timeout=timeout)
        return True
    except Exception:
        return False


def _open_profile(page, pid):
    page.evaluate("p => go('tree', p)", pid)
    page.wait_for_selector('#panel.on')


def _close_panel(page):
    if page.evaluate("() => document.getElementById('panel').classList.contains('on')"):
        page.click('#panel #x')
        page.wait_for_function("!document.getElementById('panel').classList.contains('on')")


def _close_lb(page):
    if page.evaluate("() => document.getElementById('lb').classList.contains('on')"):
        page.locator('#lb-sx:visible, #lb-x:visible').first.click()
        page.wait_for_function("!document.getElementById('lb').classList.contains('on')")


_VALID_SPA_HASH_RE = re.compile(r'^#(overview|tree|story|places|timeline|records|map)(?:/|\?|$)')


def _audit_links(page, public: pathlib.Path, scope_sel: str, label: str, problems: list):
    """Audit all visible <a> tags and internal data-* link targets inside scope_sel."""
    info = page.evaluate("""(sel) => {
        const root = document.querySelector(sel);
        if (!root) return { missingRoot: true, anchors: [], badTargets: [] };
        const isHidden = (el) => Boolean(el.closest('[hidden]'));
        const anchors = [];
        for (const a of root.querySelectorAll('a')) {
            if (isHidden(a)) continue;
            anchors.push({
                href: a.getAttribute('href'),
                target: a.getAttribute('target') || '',
                rel: a.getAttribute('rel') || '',
                nestedA: Boolean(a.querySelector('a')),
                text: (a.textContent || '').trim().slice(0, 60),
            });
        }
        const badTargets = [];
        const hasN = typeof N !== 'undefined';
        const hasS = typeof S !== 'undefined';
        for (const el of root.querySelectorAll('[data-go]')) {
            if (isHidden(el)) continue;
            const id = el.dataset.go;
            if (!id || (hasN && !N[id])) badTargets.push(`data-go=${id}`);
        }
        for (const el of root.querySelectorAll('[data-center]')) {
            if (isHidden(el)) continue;
            const id = el.dataset.center;
            if (!id || (hasN && !N[id])) badTargets.push(`data-center=${id}`);
        }
        for (const el of root.querySelectorAll('[data-map]')) {
            if (isHidden(el)) continue;
            const id = el.dataset.map;
            if (!id || (hasN && !N[id])) badTargets.push(`data-map=${id}`);
        }
        for (const el of root.querySelectorAll('[data-lbs]')) {
            if (isHidden(el)) continue;
            const sid = el.dataset.lbs;
            if (!sid || (hasS && !S[sid])) badTargets.push(`data-lbs=${sid}`);
        }
        for (const el of root.querySelectorAll('[data-stjump]')) {
            if (isHidden(el)) continue;
            const cid = el.dataset.stjump;
            if (!cid || !document.getElementById('ch-' + cid)) badTargets.push(`data-stjump=${cid}`);
        }
        for (const el of root.querySelectorAll('.fn-ref')) {
            if (isHidden(el)) continue;
            const fnId = el.dataset.fn;
            const ch = el.closest('.st-ch');
            const tgt = fnId ? document.getElementById(fnId) : null;
            if (!fnId || !tgt || (ch && !ch.contains(tgt))) badTargets.push(`data-fn=${fnId}`);
        }
        return { missingRoot: false, anchors, badTargets };
    }""", scope_sel)

    if info['missingRoot']:
        problems.append(f'{label}: scope {scope_sel!r} missing for link audit')
        return
    for bt in info['badTargets'][:10]:
        problems.append(f'{label}: broken internal link target {bt}')

    seen_local = set()
    for a in info['anchors']:
        href = a['href']
        if not href or not href.strip():
            problems.append(f"{label}: empty <a> href ({a['text']!r})")
            continue
        href = href.strip()
        if a['nestedA']:
            problems.append(f"{label}: nested <a> inside link {href!r}")
        if href.lower().startswith('javascript:'):
            problems.append(f"{label}: javascript: link {href!r}")
        elif href.startswith('#'):
            if not _VALID_SPA_HASH_RE.match(href):
                problems.append(f"{label}: bare/non-route hash link {href!r} ({a['text']!r}) would hijack SPA router")
        elif href.startswith(('http://', 'https://')):
            if a['target'] != '_blank' or 'noopener' not in a['rel']:
                problems.append(f"{label}: external link {href!r} missing target=_blank/noopener")
        else:
            rel_path = unquote(href.split('#', 1)[0].split('?', 1)[0])
            if rel_path not in seen_local:
                seen_local.add(rel_path)
                target_file = (public / rel_path).resolve()
                try:
                    target_file.relative_to(public.resolve())
                except ValueError:
                    problems.append(f"{label}: local link escapes public/: {href!r}")
                    continue
                if not target_file.exists():
                    problems.append(f"{label}: broken local link {href!r} (file missing in public/)")


def _set_lang(page, code):
    page.click('#mebtn')
    page.wait_for_selector('#mepop.on')
    page.click(f'#opt-lang button[data-lang="{code}"]')
    page.keyboard.press('Escape')
    page.wait_for_function("!document.getElementById('mepop').classList.contains('on')")


def _check_view_not_blank(page, label, width, vp_h, problems):
    """Fail if the central canvas area of a view renders as a blank single-color screen."""
    clip = {
        'x': round(width * 0.18),
        'y': round(vp_h * 0.20),
        'width': round(width * 0.64),
        'height': round(vp_h * 0.50),
    }
    png_bytes = page.screenshot(clip=clip)
    b64 = base64.b64encode(png_bytes).decode('ascii')
    unique_colors, dominant_share = page.evaluate("""async (b64) => {
        const res = await fetch('data:image/png;base64,' + b64);
        const bmp = await createImageBitmap(await res.blob());
        const c = document.createElement('canvas');
        c.width = bmp.width; c.height = bmp.height;
        const ctx = c.getContext('2d', {willReadFrequently: true});
        ctx.drawImage(bmp, 0, 0);
        const d = ctx.getImageData(0, 0, bmp.width, bmp.height).data;
        const counts = new Map();
        let total = 0, maxC = 0;
        for (let y = 0; y < bmp.height; y += 2) {
            const row = y * bmp.width * 4;
            for (let x = 0; x < bmp.width; x += 2) {
                const o = row + x * 4;
                const k = ((d[o] >> 4) << 8) | ((d[o + 1] >> 4) << 4) | (d[o + 2] >> 4);
                const c2 = (counts.get(k) || 0) + 1;
                counts.set(k, c2);
                if (c2 > maxC) maxC = c2;
                total++;
            }
        }
        bmp.close();
        return [counts.size, total ? maxC / total : 1.0];
    }""", b64)
    if unique_colors < 3 or dominant_share >= 0.99:
        problems.append(
            f'{label} rendered blank/uniform at {width}x{vp_h} '
            f'(unique_colors={unique_colors}, dominant_share={dominant_share:.3f})'
        )


def main():
    parser = argparse.ArgumentParser(description="Playwright smoke test for built family-tree site.")
    parser.add_argument("--data", default=".", help="Directory containing people.json and optional site.json")
    parser.add_argument("--public", default="public", help="Built public/ directory to test")
    parser.add_argument("--child-photos", default="child_photos.txt", help="Path to child_photos.txt")
    parser.add_argument("--viewport", choices=("all", "1280", "390"), default="all", help="Run all viewports or a single width (for parallel CI)")
    args = parser.parse_args()

    data_dir = pathlib.Path(args.data)
    public = pathlib.Path(args.public)
    child_list = pathlib.Path(args.child_photos)
    site, rules = load_site_and_rules(data_dir)
    es_on = spanish_enabled(site)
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

    widths = (1280, 390) if args.viewport == "all" else (int(args.viewport),)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in widths:
            vp_h = 667 if width == 390 else 800
            page = browser.new_page(viewport={'width': width, 'height': vp_h}, reduced_motion='reduce')
            page.on('pageerror', lambda e: problems.append(f'page error: {e}'))
            url = (public / 'index.html').resolve().as_uri()
            page.goto(f'{url}#tree')
            # 0. Welcome modal: opens on first visit, fits without scrolling, persists dismissal
            if page.evaluate("() => Boolean(typeof D !== 'undefined' && D.W)"):
                page.wait_for_selector('#welcome.on')
                if es_on:
                    for lc in ('en', 'es'):
                        page.click(f'#welcome-box .w-lang button[data-lang="{lc}"]')
                        overflow = page.evaluate("() => { const b = document.getElementById('welcome-box'); return b.scrollHeight - b.clientHeight; }")
                        if overflow > 1:
                            problems.append(f'welcome modal scrolled ({overflow}px overflow) in {lc} at {width}x{vp_h}')
                    es_text = page.locator('#welcome-box').inner_text()
                    if 'the site administrator' in es_text or 'the site maintainer' in es_text:
                        problems.append(f'welcome modal leaked English admin_name in Spanish at width {width}')
                    page.click('#welcome-box .w-lang button[data-lang="en"]')
                else:
                    if page.locator('#welcome-box .w-lang').count() > 0:
                        problems.append(f'welcome modal showed language toggle when Spanish is disabled at width {width}')
                    overflow = page.evaluate("() => { const b = document.getElementById('welcome-box'); return b.scrollHeight - b.clientHeight; }")
                    if overflow > 1:
                        problems.append(f'welcome modal scrolled ({overflow}px overflow) in en at {width}x{vp_h}')
                page.click('#welcome-cta')
                page.wait_for_function("!document.getElementById('welcome').classList.contains('on')")
                page.reload()
                if page.evaluate("() => document.getElementById('welcome').classList.contains('on')"):
                    problems.append(f'welcome modal reopened after dismissal at width {width}')
            if page.evaluate("() => Boolean(typeof D !== 'undefined' && D.L && D.L.prompt)"):
                if not _visible(page, '#launchbtn'):
                    problems.append(f'launch button not visible at width {width}')
                else:
                    page.click('#launchbtn')
                    page.wait_for_selector('#launch.on')
                    pre_txt = page.locator('#launch-pre').inner_text()
                    if 'family-tree-engine' not in pre_txt:
                        problems.append(f'launch modal missing starter prompt at width {width}')
                    page.click('#launch-x')
                    page.wait_for_function("!document.getElementById('launch').classList.contains('on')")
            for tab in ('overview', 'tree', 'story', 'places', 'timeline'):
                page.locator(f'#tabs [data-tab="{tab}"]').click()
                if not _visible(page, f'#v-{tab}.on'):
                    problems.append(f'{tab} tab did not open at width {width}')

            # 0b. Places & Tree canvas views must render visible, unoccluded, non-blank content
            page.goto(f'{url}#places')
            page.wait_for_selector('#v-places.on')
            page.wait_for_timeout(280)
            places_state = page.evaluate("""() => {
                const cv = document.getElementById('map-cv');
                const svg = document.getElementById('map');
                const r = cv ? cv.getBoundingClientRect() : {width: 0, height: 0};
                const svgBg = svg ? getComputedStyle(svg).backgroundColor : 'none';
                const pinCount = typeof pins !== 'undefined' ? pins.length : 0;
                const visPin = (typeof pins !== 'undefined' ? pins : []).find(
                    p => p.x > 40 && p.x < r.width - 40 && p.y > 70 && p.y < r.height - 90
                        && document.elementFromPoint(r.left + p.x, r.top + p.y) === cv
                );
                return {
                    cvW: cv ? cv.width : 0,
                    cvH: cv ? cv.height : 0,
                    rectW: r.width,
                    rectH: r.height,
                    svgBg,
                    pinCount,
                    visPin: visPin ? {x: r.left + visPin.x, y: r.top + visPin.y, name: visPin.name} : null,
                };
            }""")
            if places_state['cvW'] <= 0 or places_state['cvH'] <= 0 or places_state['rectW'] < 100 or places_state['rectH'] < 100:
                problems.append(f"places #map-cv missing or zero-sized at width {width}: {places_state}")
            if places_state['svgBg'] not in ('rgba(0, 0, 0, 0)', 'transparent', 'none'):
                problems.append(f"places #map SVG has opaque background {places_state['svgBg']!r} occluding #map-cv at width {width}")
            if places_state['pinCount'] <= 0:
                problems.append(f"places rendered 0 map pins at width {width}")
            _check_view_not_blank(page, 'places map', width, vp_h, problems)
            page.emulate_media(reduced_motion='no-preference')
            page.evaluate("() => { if (typeof renderArcFlows === 'function') renderArcFlows(false); }")
            zoom_info = page.evaluate("""() => {
                const origM = {...M};
                const origStroke = CanvasRenderingContext2D.prototype.stroke;
                const dpr = window.devicePixelRatio || 1;
                let maxPx = 0, solidMaxPx = 0, dashedMaxPx = 0, dashedAtLowZoom = 0;
                const tgt = (typeof pins !== 'undefined' && pins.length) ? {lat: pins[0].lat, lon: pins[0].lon} : origM;
                const runAt = (k, onStroke) => {
                    CanvasRenderingContext2D.prototype.stroke = function(...a) {
                        const t = this.getTransform();
                        const scale = Math.hypot(t.a, t.b) / dpr;
                        if (scale > 2) onStroke(this, this.lineWidth * scale);
                        return origStroke.apply(this, a);
                    };
                    try {
                        M = clampMap({lat: tgt.lat, lon: tgt.lon, k});
                        renderMapCanvas();
                    } finally {
                        CanvasRenderingContext2D.prototype.stroke = origStroke;
                    }
                };
                try {
                    runAt(4, (ctx) => {
                        if (ctx.getLineDash().length) dashedAtLowZoom++;
                    });
                    runAt(100, (ctx, px) => {
                        maxPx = Math.max(maxPx, px);
                        if (ctx.getLineDash().length) dashedMaxPx = Math.max(dashedMaxPx, px);
                        else solidMaxPx = Math.max(solidMaxPx, px);
                    });
                } finally {
                    M = origM;
                    renderMapCanvas();
                }
                const flows = document.querySelectorAll('#map .arc-flow');
                const flowAnim = flows.length ? getComputedStyle(flows[0]).animationName : '';
                return {
                    maxPx, solidMaxPx, dashedMaxPx, dashedAtLowZoom,
                    hasAdmin1: Boolean(D.B && D.B.length),
                    arcCount: typeof pinArcs !== 'undefined' ? pinArcs.length : 0,
                    flowCount: flows.length,
                    flowAnim,
                };
            }""")
            if zoom_info['maxPx'] > 3.0:
                problems.append(f"places zoomed coastline stroke blew up to {zoom_info['maxPx']:.1f}px at k=100 (width {width})")
            if zoom_info['hasAdmin1']:
                if zoom_info['dashedAtLowZoom'] > 0:
                    problems.append(f"places drew state/territory lines at low zoom k=4 (width {width})")
                if zoom_info['dashedMaxPx'] <= 0:
                    problems.append(f"places did not draw state/territory lines at k=100 (width {width})")
                elif zoom_info['dashedMaxPx'] >= zoom_info['solidMaxPx']:
                    problems.append(
                        f"places state lines ({zoom_info['dashedMaxPx']:.2f}px) not thinner than country borders ({zoom_info['solidMaxPx']:.2f}px) at width {width}"
                    )
            if zoom_info['arcCount'] > 0 and (zoom_info['flowCount'] <= 0 or zoom_info['flowAnim'] != 'arcFlow'):
                problems.append(
                    f"places journey flow animation missing (arcs={zoom_info['arcCount']}, flows={zoom_info['flowCount']}, anim={zoom_info['flowAnim']!r}) at width {width}"
                )
            page.emulate_media(reduced_motion='reduce')
            if places_state['visPin']:
                page.mouse.click(places_state['visPin']['x'], places_state['visPin']['y'])
                page.wait_for_selector('#panel.on')
                if not page.locator('#panel .per').count():
                    problems.append(f"clicking places pin {places_state['visPin']['name']!r} showed no people at width {width}")
                if not page.locator('#pl-q').count():
                    problems.append(f"places inspector missing #pl-q filter input at width {width}")
                # A pin's People tab lists everyone its map badge counts, including people not born there.
                # The demo family has no such visitor, so add one to the pin for this check.
                counts = page.evaluate("""() => {
                    const k = 0, p = pins[k], visitor = ids.find(i => !p.people.has(i));
                    p.people.add(visitor);
                    renderPinList(k);
                    document.querySelector('#panel [data-plt="people"]').click();
                    const got = {badge: p.people.size, born: p.ids.length,
                        tab: Number(document.querySelector('#panel [data-plt="people"]').textContent.replace(/\\D/g, '')),
                        rows: document.querySelectorAll('#pl-body .per').length};
                    p.people.delete(visitor);
                    renderPinList(k);
                    return got;
                }""")
                if counts['tab'] != counts['badge'] or counts['rows'] != min(counts['badge'], 150):
                    problems.append(f"places People tab differs from map badge at width {width}: {counts}")
                # Changing a map filter refreshes the open panel
                stale = page.evaluate("""() => {
                    const shown = () => Number(document.querySelector('#panel [data-plt="people"]').textContent.replace(/\\D/g, ''));
                    const k = pins.map((p, i) => i).sort((a, b) => pins[b].people.size - pins[a].people.size)[0];
                    renderPinList(k);
                    const name = pins[k].name, was = [mapMinYr, mapMaxYr, mapEndpoints], out = [];
                    for (const [min, max, ends] of [[null, null, true], [1900, null, false], [null, 1900, true]]) {
                        [mapMinYr, mapMaxYr, mapEndpoints] = [min, max, ends];
                        drawMap(false, false);
                        const pin = pins.find(p => p.places.some(g => g.name === name));
                        const open = document.getElementById('panel').classList.contains('on');
                        if (pin ? !open || shown() !== pin.people.size : open) out.push({min, max, ends, pin: pin && pin.people.size, open});
                        if (!open) break;
                    }
                    [mapMinYr, mapMaxYr, mapEndpoints] = was;
                    drawMap(false, false);
                    renderPinList(pins.findIndex(p => p.places.some(g => g.name === name)));
                    return out;
                }""")
                if stale:
                    problems.append(f"places panel did not follow map filters at width {width}: {stale}")
                if page.locator('#panel [data-plt="events"]').count():
                    page.click('#panel [data-plt="events"]')
                    if not page.locator('#pl-body').count():
                        problems.append(f"places inspector events tab failed at width {width}")
                _audit_links(page, public, '#panel', f'places inspector w={width}', problems)
                if page.locator('#panel [data-go]').count():
                    page.locator('#panel [data-go]').first.click()
                    if not _visible(page, '#panel [data-pt]', timeout=2000):
                        problems.append(f"clicking person in places inspector did not open profile at width {width}")
                _close_panel(page)
            if page.evaluate("() => Boolean(STORY && STORY.chapters && STORY.chapters.length)"):
                story_pin_idx = page.evaluate("() => pins.findIndex(p => _pinStoryChapters(p).length > 0)")
                if story_pin_idx >= 0:
                    page.evaluate("k => renderPinList(k)", story_pin_idx)
                    page.wait_for_selector('#panel.on')
                    if page.locator('#panel [data-plt="stories"]').count():
                        page.click('#panel [data-plt="stories"]')
                    if not page.locator('#panel .pstory-card[data-stch]').count():
                        problems.append(f"places story pin {story_pin_idx} missing .pstory-card[data-stch] at width {width}")
                    _close_panel(page)

            # 0c. Interactive Document Reader, Illustrated Story Reader, and Timeline Stories (when present)
            first_ann = page.evaluate("() => Object.keys(ANNOT || {})[0] || null")
            if first_ann:
                page.evaluate("u => openLbUrl(u)", first_ann)
                page.wait_for_selector('#lb.on')
                _audit_links(page, public, '#lb', f'document reader w={width}', problems)
                if not page.evaluate("() => document.getElementById('lb').classList.contains('has-doc')"):
                    problems.append(f"annotated document {first_ann!r} did not activate #lb.has-doc at width {width}")
                if page.locator('#lb-side .lb-co').count():
                    page.locator('#lb-side .lb-co').first.click()
                    if page.evaluate("() => document.getElementById('lb-box').hidden"):
                        problems.append(f"clicking callout on {first_ann!r} did not show #lb-box at width {width}")
                if page.locator('#lb-side [data-lbtab="text"]').count():
                    page.click('#lb-side [data-lbtab="text"]')
                    if not page.locator('#lb-side .lb-txt').count():
                        problems.append(f"Parsed text tab on {first_ann!r} did not render .lb-txt at width {width}")
                    page.click('#lb-side [data-lbtab="inspect"]')
                if page.locator('#lb-side [data-lbcmp]').count():
                    page.locator('#lb-side [data-lbcmp]').first.click()
                    if not page.locator('#lb-side [data-lbback]').count():
                        problems.append(f"Related record link on {first_ann!r} did not show back button at width {width}")
                    page.click('#lb-side [data-lbback]')
                # Verify URL state persistence across page reload
                page.reload()
                if not _visible(page, '#lb.on', timeout=4000):
                    problems.append(f"Document reader did not persist across reload for {first_ann!r} at width {width}")
                page.click('#lb-sx')
                page.wait_for_function("!document.getElementById('lb').classList.contains('on')")

            if page.evaluate("() => Boolean(typeof ids !== 'undefined' && ids.length)"):
                page.goto(f'{url}#overview')
                page.wait_for_selector('#v-overview.on')
                _audit_links(page, public, '#overview', f'overview dashboard w={width}', problems)
                if page.locator('#overview [data-flist]').count():
                    page.locator('#overview [data-flist]').first.click()
                    if not _visible(page, '#panel.on', timeout=2000):
                        problems.append(f"overview [data-flist] link did not open panel at width {width}")
                    _close_panel(page)
                page.locator('#tabs [data-tab="story"]').click()
                page.wait_for_selector('#v-story.on')
                # Book mode is the default: verify Cover CTA, bottom Cover nav, and Up Next card
                if not page.locator('#story .st-cover').count():
                    problems.append(f"Family Story reader did not default to Book Cover at width {width}")
                if not page.locator('#story .st-start-cta[data-stjump]').count():
                    problems.append(f"Book Cover missing prominent Start Reading CTA at width {width}")
                else:
                    page.locator('#story .st-start-cta[data-stjump]').first.click()
                    if not page.locator('#story .st-ch').count():
                        problems.append(f"Clicking Start Reading CTA did not open first chapter at width {width}")
                    if not page.locator('#story .st-fam').count():
                        problems.append(f"Family Story reader missing Close Family section at width {width}")
                    if page.locator('#story .st-upnext[data-stjump]').count():
                        nxt_book = page.locator('#story .st-upnext[data-stjump]').first.get_attribute('data-stjump')
                        page.locator('#story .st-upnext[data-stjump]').first.click()
                        if page.evaluate("() => activeStoryCh") != nxt_book:
                            problems.append(f"Clicking Book Up Next card did not advance to {nxt_book!r} at width {width}")
                    # Return to Cover and verify Continue Reading progress persists
                    page.evaluate("() => jumpToStoryCh('__COVER__', false)")
                    if not page.locator('#story .st-ctoc-row.is-read').count():
                        problems.append(f"Book Cover TOC did not mark read chapters at width {width}")
                # Verify Full-Screen reading mode toggles cleanly on desktop & mobile
                if not page.locator('#story .st-bbar [data-stfs]').count():
                    problems.append(f"Book bar missing full-screen toggle button at width {width}")
                else:
                    page.locator('#story .st-bbar [data-stfs]').first.click()
                    if not page.evaluate("() => document.body.classList.contains('story-fs')"):
                        problems.append(f"Clicking full-screen toggle did not enable body.story-fs at width {width}")
                    if page.locator('header').is_visible():
                        problems.append(f"Full-screen mode did not hide header at width {width}")
                    page.locator('#story .st-bbar [data-stfs]').first.click()
                    if page.evaluate("() => document.body.classList.contains('story-fs')"):
                        problems.append(f"Clicking full-screen toggle a second time did not exit body.story-fs at width {width}")
                # Switch to Scroll mode to exercise continuous scroll, rail, and all-chapters link/media audits
                page.locator('#story [data-stv="scroll"]').click()
                if not page.locator('#story .st-ch').count():
                    problems.append(f"Family Story scroll mode rendered 0 chapters at width {width}")
                if not page.locator('#story .st-fam').count():
                    problems.append(f"Family Story scroll mode missing Close Family section at width {width}")
                if page.locator('#story [data-stf="all"]').count():
                    page.locator('#story [data-stf="all"]').first.click()
                _audit_links(page, public, '#story', f'family story w={width}', problems)
                dead = page.evaluate("() => [...document.querySelectorAll('#story .st-ch img')].filter(i => !i.closest('[data-lb],[data-lburl],[data-lbs],[data-go],.wipe-frame')).map(i => i.getAttribute('src'))")
                if dead:
                    problems.append(f"Story images that do not open anything at width {width}: {dead}")
                if page.locator('#story .st-scene [data-lb]').count():
                    page.locator('#story .st-scene [data-lb]').first.click()
                    if not _visible(page, '#lb.on', timeout=2000):
                        problems.append(f"Clicking a story photo did not open lightbox at width {width}")
                    _close_lb(page)
                fn_refs = page.locator('#story .fn-ref')
                fn_count = fn_refs.count()
                if fn_count:
                    sample_idxs = sorted({0, fn_count // 2, fn_count - 1})
                    for idx in sample_idxs:
                        fn_btn = fn_refs.nth(idx)
                        fn_target = fn_btn.get_attribute('data-fn')
                        fn_btn.scroll_into_view_if_needed()
                        page.wait_for_timeout(300)
                        before_hash = page.evaluate("() => location.hash")
                        fn_btn.click()
                        after_hash = page.evaluate("() => location.hash")
                        norm_before = re.sub(r'([?&])ch=[^&]*&?', r'\1', before_hash).rstrip('?&')
                        norm_after = re.sub(r'([?&])ch=[^&]*&?', r'\1', after_hash).rstrip('?&')
                        if not _visible(page, '#v-story.on', timeout=2000):
                            problems.append(f"Clicking story superscript source link #{idx} left Story at width {width}")
                        elif norm_after != norm_before or not after_hash.startswith('#story'):
                            problems.append(f"Clicking story superscript source link #{idx} mutated hash {before_hash!r} -> {after_hash!r} at width {width}")
                        elif fn_target and not page.locator(f'#{fn_target}').count():
                            problems.append(f"Story superscript source target #{fn_target} missing at width {width}")
                if page.locator('#story .st-nav[data-stjump]').count() > 1:
                    page.evaluate("() => { const v = document.getElementById('v-story'); if (v) v.scrollTo({top: 0, behavior: 'instant'}); }")
                    page.locator('#story .st-nav[data-stjump]').nth(1).click()
                    if not _visible(page, '#v-story.on', timeout=2000):
                        problems.append(f"Clicking story chapter rail link left Story at width {width}")
                if page.locator('#story .st-plink[data-go]').count():
                    page.locator('#story .st-plink[data-go]').first.click()
                    if not _visible(page, '#panel.on', timeout=2000) or not _visible(page, '#v-story.on', timeout=2000):
                        problems.append(f"Clicking story inline person link failed at width {width}")
                    _close_panel(page)
                if page.locator('#story .st-fn [data-lbs]').count():
                    page.evaluate("() => { const b = document.querySelector('#story .st-fn [data-lbs]'); const dt = b && b.closest('details'); if (dt) dt.open = true; }")
                    page.locator('#story .st-fn [data-lbs]').first.click()
                    if not _visible(page, '#lb.on', timeout=2000):
                        problems.append(f"Clicking story source scan button did not open lightbox at width {width}")
                    else:
                        _audit_links(page, public, '#lb', f'story source lightbox w={width}', problems)
                    _close_lb(page)
                if page.locator('#story .st-ch.st-close .st-acts, #story .st-ch.st-close .st-ask-row').count():
                    problems.append(f"Close Family intro chapter should not render .st-acts or .st-ask-row at width {width}")
                if page.locator('#story .st-map [data-map]').count():
                    page.locator('#story .st-map [data-map]').first.click()
                    if not _visible(page, '#v-places.on', timeout=2000):
                        problems.append(f"Story map View on Map link did not open Places at width {width}")
                    page.wait_for_timeout(900)
                    off = page.evaluate("() => { const r = document.getElementById('map').getBoundingClientRect(); return pins.filter(p => p.x < 0 || p.x > r.width || p.y < 0 || p.y > r.height).length; }")
                    if off:
                        problems.append(f"Story View on Map left {off} map dots off screen at width {width}")
                    page.goto(f'{url}#story')
                    page.wait_for_selector('#v-story.on')
                if page.locator('#story .st-tree [data-stfull]').count():
                    page.locator('#story .st-tree [data-stfull]').first.click()
                    if not _visible(page, '#v-tree.on', timeout=2000):
                        problems.append(f"Story mini-tree Explore on Tree link did not open Tree at width {width}")
                    page.goto(f'{url}#story')
                    page.wait_for_selector('#v-story.on')
                if page.locator('#story [data-stf="mine"]').count():
                    page.locator('#story [data-stf="mine"]').first.click()
                if page.locator('#story .st-ch').count() > 1 and not page.locator('#story .st-stepnav .st-step[data-stjump]').count():
                    problems.append(f"Family Story reader missing bottom Next/Prev chapter nav at width {width}")
                if page.locator('#story .st-stepnav .st-step.next[data-stjump]').count():
                    nxt_ch = page.locator('#story .st-stepnav .st-step.next[data-stjump]').first.get_attribute('data-stjump')
                    page.locator('#story .st-stepnav .st-step.next[data-stjump]').first.click()
                    if page.evaluate("() => activeStoryCh") != nxt_ch or f'ch={nxt_ch}' not in page.evaluate("() => location.hash"):
                        problems.append(f"Clicking Next chapter button did not update activeStoryCh/hash to {nxt_ch!r} at width {width}")

                # Live Research clues / Clean view toggle across Story (Book + Scroll), Overview, and Tree gap drawer
                lead_ch = page.evaluate("""() => {
                    const {mine, ext} = buildPersonalChapters(storyMe());
                    for (const {ch, isClose} of [...mine, ...ext]) {
                        if (isClose || !ch.branch_person || !N[ch.branch_person] || N[ch.branch_person].u13) continue;
                        const bpAnc = anc[ch.branch_person] || (anc[ch.branch_person] = up(ch.branch_person));
                        for (const [aid, d] of bpAnc) {
                            if (d <= 4 && !N[aid].pub && !N[aid].lv && !N[aid].u13 && (RQ[aid] || N[aid].pa.length < 2)) return ch.id;
                        }
                    }
                    return null;
                }""")
                if lead_ch and width >= 1200:
                    page.locator('#story [data-stv="book"]').click()
                    page.evaluate("cid => jumpToStoryCh(cid, false)", lead_ch)
                    page.click('#mebtn')
                    page.wait_for_selector('#mepop.on')
                    page.locator('#opt-rcues button[data-rc="on"]').click()
                    if not page.locator('#story .st-rcue').count():
                        problems.append(f"Toggling Research clues ON in Story book mode did not render .st-rcue live at width {width}")
                    page.locator('#opt-rcues button[data-rc="off"]').click()
                    if page.locator('#story .st-rcue, #story .st-optin').count():
                        problems.append(f"Toggling Clean view ON in Story book mode did not remove .st-rcue/.st-optin live at width {width}")
                    # Verify scroll mode updates live too
                    page.click('#mebtn')
                    page.locator('#story [data-stv="scroll"]').click()
                    page.click('#mebtn')
                    page.wait_for_selector('#mepop.on')
                    page.locator('#opt-rcues button[data-rc="on"]').click()
                    if not page.locator('#story .st-rcue').count():
                        problems.append(f"Toggling Research clues ON in Story scroll mode did not render .st-rcue live at width {width}")
                    # Switch to Overview without refresh: Research sub-tab should appear
                    page.click('#mebtn')
                    page.locator('#tabs [data-tab="overview"]').click()
                    page.wait_for_selector('#v-overview.on')
                    if not page.locator('#ov-seg button[data-ovm="research"]').count():
                        problems.append(f"Overview did not reflect Research clues ON toggled from Story at width {width}")
                    # Toggle OFF from Overview, then switch back to Story: Story cache must be invalidated
                    page.click('#mebtn')
                    page.wait_for_selector('#mepop.on')
                    page.locator('#opt-rcues button[data-rc="off"]').click()
                    if page.locator('#ov-seg button[data-ovm="research"]').count():
                        problems.append(f"Toggling Clean view ON did not remove Overview Research tab live at width {width}")
                    page.click('#mebtn')
                    page.locator('#tabs [data-tab="story"]').click()
                    page.wait_for_selector('#v-story.on')
                    if page.locator('#story .st-rcue, #story .st-optin').count():
                        problems.append(f"Story retained stale .st-rcue/.st-optin after toggling Clean view on Overview at width {width}")
                    # Tree gap drawer closes immediately when toggling Clean view ON
                    gap_id = page.evaluate("() => ids.find(i => !N[i].pub && !N[i].lv && !N[i].u13 && N[i].pa.length < 2) || null")
                    if gap_id:
                        page.click('#mebtn')
                        page.wait_for_selector('#mepop.on')
                        page.locator('#opt-rcues button[data-rc="on"]').click()
                        page.click('#mebtn')
                        page.evaluate("id => gapPanel(id)", gap_id)
                        if _visible(page, '#panel.on', timeout=2000):
                            page.click('#mebtn')
                            page.wait_for_selector('#mepop.on')
                            page.locator('#opt-rcues button[data-rc="off"]').click()
                            if page.evaluate("() => document.getElementById('panel').classList.contains('on')"):
                                problems.append(f"Toggling Clean view ON did not close open Tree gap drawer live at width {width}")
                            page.click('#mebtn')
                    # Tree Display popover 3-state Research clues control (Off | Active | All) + 4-tier legend filters & SVG icons
                    page.locator('#tabs [data-tab="tree"]').click()
                    page.wait_for_selector('#v-tree.on')
                    page.click('#optbtn')
                    page.wait_for_selector('#opts.on')
                    page.locator('#opt-gaps-pill button[data-gf="all"]').click()
                    if page.evaluate("() => !isResearchOn() || gapFilter !== 'all'"):
                        problems.append(f"Display Research clues 'All' did not enable research clues at width {width}")
                    leg_info = page.evaluate("""() => {
                        const sep = document.querySelector('#legend .leg-sep');
                        const hd = sep ? sep.querySelector('.leg-sep-hd')?.textContent?.trim() : '';
                        const btns = [...document.querySelectorAll('#legend .leg-sep button[data-lf]')];
                        const svgs = btns.every(b => Boolean(b.querySelector('.leg-sw svg.g-ico')));
                        return {hd, keys: btns.map(b => b.dataset.lf), svgs};
                    }""")
                    if leg_info['keys'] and not leg_info['svgs']:
                        problems.append(f"Legend research swatches missing crisp SVG .g-ico icons at width {width}")
                    for lk in leg_info['keys']:
                        page.locator(f'#legend .leg-sep button[data-lf="{lk}"]').click()
                        if page.evaluate("() => legFilter") != lk:
                            problems.append(f"Clicking legend research filter {lk} did not set legFilter at width {width}")
                        page.locator(f'#legend .leg-sep button[data-lf="{lk}"]').click()
                    if not page.locator('#opts.on').count():
                        page.click('#optbtn')
                        page.wait_for_selector('#opts.on')
                    page.locator('#opt-gaps-pill button[data-gf="active"]').click()
                    if page.evaluate("() => fanCells.some(c => c.gap && (c.gapKind === 'blk' || c.gapKind === 'exh'))"):
                        problems.append(f"Display Research clues 'Active' still rendered Blocked/Exhausted wedges at width {width}")
                    page.locator('#opt-gaps-pill button[data-gf="off"]').click()
                    if page.evaluate("() => isResearchOn() || fanCells.some(c => c.gap)"):
                        problems.append(f"Display Research clues 'Off' did not hide gap wedges at width {width}")
                    page.click('#optbtn')

            # 0d. Records (Gallery & Sources under Overview) and Timeline (Events & Stories) link audits
            page.goto(f'{url}#records')
            page.wait_for_selector('#v-overview.on')
            _audit_links(page, public, '#overview', f'records gallery w={width}', problems)
            if page.locator('#overview [data-lb]').count():
                page.locator('#overview [data-lb]').first.click()
                if not _visible(page, '#lb.on', timeout=2000):
                    problems.append(f"Records gallery item did not open lightbox at width {width}")
                else:
                    if not page.evaluate("() => document.getElementById('lb').classList.contains('has-doc') && !document.getElementById('lb-side').hidden"):
                        problems.append(f"Records gallery item did not show lightbox details side panel at width {width}")
                    _audit_links(page, public, '#lb', f'records gallery lightbox w={width}', problems)
                _close_lb(page)
            if page.locator('#rec-sel').count():
                page.select_option('#rec-sel', 'src:all')
                _audit_links(page, public, '#overview', f'records sources w={width}', problems)
                if page.locator('#overview [data-lbs]').count():
                    page.locator('#overview [data-lbs]').first.click()
                    if not _visible(page, '#lb.on', timeout=2000):
                        problems.append(f"Records source scan button did not open lightbox at width {width}")
                    else:
                        _audit_links(page, public, '#lb', f'records source lightbox w={width}', problems)
                    _close_lb(page)
                if page.locator('#overview [data-go]').count():
                    page.locator('#overview [data-go]').first.click()
                    if not _visible(page, '#panel.on', timeout=2000) or not _visible(page, '#v-overview.on', timeout=2000):
                        problems.append(f"Records source person link failed at width {width}")
                    _close_panel(page)

            page.goto(f'{url}#timeline')
            page.wait_for_selector('#v-timeline.on')
            _audit_links(page, public, '#timeline', f'timeline events w={width}', problems)
            if page.locator('#timeline [data-jump]').count():
                page.locator('#timeline [data-jump]').first.click()
                if not _visible(page, '#v-timeline.on', timeout=2000):
                    problems.append(f"Timeline century jump link left Timeline at width {width}")
            if page.locator('#timeline [data-go]').count():
                page.locator('#timeline [data-go]').first.click()
                if not _visible(page, '#panel.on', timeout=2000) or not _visible(page, '#v-timeline.on', timeout=2000):
                    problems.append(f"Timeline person link failed at width {width}")
                _close_panel(page)

            if page.evaluate("() => Boolean(STORY && STORY.timeline && STORY.timeline.length)"):
                page.goto(f'{url}#timeline')
                page.wait_for_selector('#v-timeline.on')
                page.click('#timeline [data-tlv="stories"]')
                _audit_links(page, public, '#timeline', f'timeline stories w={width}', problems)
                if not page.locator('#timeline .tl-st').count():
                    problems.append(f"Timeline Stories rendered 0 cards at width {width}")
                if page.locator('#timeline .tl-st-ch').count():
                    page.locator('#timeline .tl-st-ch').first.click()
                    if not _visible(page, '#v-story.on', timeout=4000) or not page.locator('#story .st-ch').count():
                        problems.append(f"Read in Family Story link did not navigate to Story chapter at width {width}")
                    page.goto(f'{url}#timeline')
                    page.wait_for_selector('#v-timeline.on')
                if page.locator('#timeline [data-tlv="events"]').count():
                    page.click('#timeline [data-tlv="events"]')

            page.goto(f'{url}#tree')
            page.wait_for_selector('#v-tree.on')
            page.wait_for_timeout(280)
            _check_view_not_blank(page, 'tree chart', width, vp_h, problems)
            page.click('#mebtn')
            page.wait_for_selector('#mepop.on')
            # As dropdown keyboard navigation: type -> ArrowDown/ArrowUp -> Enter selects highlighted match
            if width >= 1200:
                prev_me = page.evaluate("() => me")
                active_id = page.evaluate("() => document.activeElement && document.activeElement.id")
                if active_id != 'meq':
                    problems.append(f"As dropdown did not focus #meq on open: activeElement={active_id!r}")
                page.keyboard.type('a')
                if not _visible(page, '#mehits [data-me]', timeout=3000):
                    dbg = page.evaluate("() => ({ae: document.activeElement?.id, val: document.getElementById('meq')?.value, html: document.getElementById('mehits')?.innerHTML.slice(0,120), on: document.getElementById('mepop')?.classList.contains('on')})")
                    problems.append(f"As dropdown typing did not render matches: {dbg}")
                    me_hit_ids = []
                else:
                    me_hit_ids = page.evaluate("() => [...document.querySelectorAll('#mehits [data-me]')].map(b => b.dataset.me)")
                if len(me_hit_ids) >= 2:
                    hi0 = page.evaluate("() => document.querySelector('#mehits [data-me].hi')?.dataset.me || null")
                    if hi0 != me_hit_ids[0]:
                        problems.append(f"As dropdown did not highlight first match: got {hi0!r}, want {me_hit_ids[0]!r}")
                    page.keyboard.press('ArrowDown')
                    hi1 = page.evaluate("() => document.querySelector('#mehits [data-me].hi')?.dataset.me || null")
                    if hi1 != me_hit_ids[1]:
                        problems.append(f"As dropdown ArrowDown did not highlight second match: got {hi1!r}, want {me_hit_ids[1]!r}")
                    page.keyboard.press('ArrowUp')
                    hi_back = page.evaluate("() => document.querySelector('#mehits [data-me].hi')?.dataset.me || null")
                    if hi_back != me_hit_ids[0]:
                        problems.append(f"As dropdown ArrowUp did not return to first match: got {hi_back!r}, want {me_hit_ids[0]!r}")
                    page.keyboard.press('ArrowDown')
                    page.keyboard.press('Enter')
                    page.wait_for_function("!document.getElementById('mepop').classList.contains('on')")
                    after_me = page.evaluate("() => me")
                    if after_me != me_hit_ids[1]:
                        problems.append(f"As dropdown Enter did not select highlighted match: got {after_me!r}, want {me_hit_ids[1]!r}")
                    # restore previous perspective and reopen #mepop for the privacy check below
                    page.evaluate("id => setMe(id, false)", prev_me)
                    page.click('#mebtn')
                    page.wait_for_selector('#mepop.on')
            page.click('#me-priv')
            if not _visible(page, '#priv'):
                problems.append('data privacy dialog did not open')
            page.keyboard.press('Escape')
            page.click('#askbtn')
            if not _visible(page, '#askpanel.on'):
                problems.append('Tory drawer did not open')
            elif not page.locator('#ask-thread').count():
                problems.append('Tory drawer missing #ask-thread')
            page.click('#ask-x')
            page.wait_for_function("!document.getElementById('askpanel').classList.contains('on')")

            # 1. under13 profile check
            if child_id and page.evaluate("id => Boolean(typeof N !== 'undefined' && N[id])", child_id):
                if not page.evaluate("id => N[id].u13 === 1 && _closeFamilyChapter(id) === null", child_id):
                    problems.append(f'under13 {child_id} missing u13 flag or _closeFamilyChapter not suppressed at width {width}')
                _open_profile(page, child_id)
                panel_text = page.locator('#panel').inner_text()
                for heading in ('Career & Work', 'Carrera y trabajo', 'In the News', 'En las noticias', 'Featured in Family Stories', 'En Historias Familiares'):
                    if heading in panel_text:
                        problems.append(f'under13 {child_id} leaked heading {heading!r} at width {width}')
                if page.locator('#panel .career-card, #panel .news-card, #panel .pstory-card').count():
                    problems.append(f'under13 {child_id} rendered career/news/story card at width {width}')
                if page.locator('#panel .facts').count():
                    problems.append(f'under13 {child_id} rendered .facts rows at width {width}')
                _close_panel(page)

            # 1b. auto branch chapter link in profile drawer (non-under13 person with br-* match)
            br_person = page.evaluate("""() => {
                const {mine} = buildPersonalChapters(storyMe());
                const auto = mine.find(x => x.auto && x.ch && x.ch.branch_person && !N[x.ch.branch_person]?.u13);
                if (!auto) return null;
                const pid = auto.ch.branch_person;
                const hasWritten = (STORY && STORY.chapters || []).some(ch => ch.branch_person === pid || _chapterPids(ch).includes(pid));
                return hasWritten ? null : pid;
            }""")
            if br_person:
                _open_profile(page, br_person)
                if not page.locator('#panel .pstory-card[data-stch^="br-"]').count():
                    problems.append(f'profile {br_person} missing auto branch chapter link at width {width}')
                _close_panel(page)

            # 2. living profile with careers/news (when present in N)
            living_info = page.evaluate(
                "() => { const id = Object.keys(N).find(k => N[k].lv && ((N[k].cr && N[k].cr.length) || (N[k].nw && N[k].nw.length)));"
                " return id ? {id, cr: (N[id].cr || []).length, ed: (N[id].ed || []).length, nw: (N[id].nw || []).length} : null; }"
            )
            if living_info:
                _open_profile(page, living_info['id'])
                if not page.locator('#panel [data-privacy]').count():
                    problems.append(f"living {living_info['id']} missing inline data privacy link at width {width}")
                else:
                    page.click('#panel [data-privacy]')
                    if not _visible(page, '#priv'):
                        problems.append(f"living {living_info['id']} inline data privacy link did not open dialog at width {width}")
                    page.keyboard.press('Escape')
                    page.wait_for_function("!document.getElementById('priv').classList.contains('on')")
                if living_info['cr'] and page.locator('#panel .career-card').count() != living_info['cr'] + living_info['ed']:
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
                " return id ? {id, cr: (N[id].cr || []).length, ed: (N[id].ed || []).length, nw: (N[id].nw || []).length} : null; }"
            )
            if dec_info:
                _open_profile(page, dec_info['id'])
                headings_en = page.evaluate("() => [...document.querySelectorAll('#panel h3')].map(h => h.textContent)")
                has_bd = page.evaluate("id => Boolean((N[id].bd||N[id].bt||N[id].b) && (N[id].dd||N[id].dt||N[id].d))", dec_info['id'])
                if has_bd:
                    if not any('Life timeline' in h for h in headings_en):
                        problems.append(f"deceased {dec_info['id']} missing Life timeline heading at width {width}")
                    if not page.locator('#panel .life-ev.k-born').count():
                        problems.append(f"deceased {dec_info['id']} missing Born event in life timeline at width {width}")
                    if not page.locator('#panel .life-ev.k-died').count():
                        problems.append(f"deceased {dec_info['id']} missing Died event in life timeline at width {width}")
                if dec_info['cr']:
                    if not any('Career & Work' in h for h in headings_en):
                        problems.append(f"deceased {dec_info['id']} missing Career & Work heading at width {width}")
                    if page.locator('#panel .career-card').count() != dec_info['cr'] + dec_info['ed']:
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
                for pt in ('story', 'family', 'sources'):
                    if page.locator(f'#panel [data-pt="{pt}"]').count():
                        page.click(f'#panel [data-pt="{pt}"]')
                        _audit_links(page, public, '#panel', f'profile {dec_info["id"]} tab={pt} w={width}', problems)
                        if pt == 'sources' and page.locator('#panel [data-lbs]').count():
                            page.locator('#panel [data-lbs]').first.click()
                            if not _visible(page, '#lb.on', timeout=2000):
                                problems.append(f"profile {dec_info['id']} source scan button did not open lightbox at width {width}")
                            else:
                                _audit_links(page, public, '#lb', f'profile source lightbox w={width}', problems)
                            _close_lb(page)

                _close_panel(page)
                if es_on:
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
                else:
                    page.click('#mebtn')
                    page.wait_for_selector('#mepop.on')
                    if page.locator('#og-lang').is_visible():
                        problems.append(f'As: menu showed language toggle when Spanish is disabled at width {width}')
                    page.keyboard.press('Escape')
                    page.wait_for_function("!document.getElementById('mepop').classList.contains('on')")

            # 4. Ancestor tree button from drawer must redraw chart immediately (without refresh)
            #    and show a dismissible focus chip instead of the removed legacy #whodock pill
            page.goto(f'{url}#tree')
            if page.locator('#whodock').count():
                problems.append(f'Legacy #whodock element still present at width {width}')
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
                if not _visible(page, '#tree-chips [data-tclr="focus"]', timeout=2000):
                    problems.append(f'Dismissible focus chip not visible when focused on {center_id!r} at width {width}')
                else:
                    page.click('#tree-chips [data-tclr="focus"]')
                    page.wait_for_function(
                        "expected => document.querySelector('#fang .hub')?.dataset.i === expected",
                        arg=orig_focus,
                    )
                    if page.locator('#tree-chips [data-tclr="focus"]').count():
                        problems.append(f'Focus chip remained after dismissing back to {orig_focus!r} at width {width}')

            page.goto(f'{url}#tree/{ask_profile_id}')
            page.reload()
            page.wait_for_selector('#panel.on')
            if page.locator('#panel [data-askp]').count():
                problems.append(f'Offline file:// profile should hide Ask button at width {width}')
            page.click('#askbtn')
            if not _visible(page, '#askpanel.on', timeout=2000):
                problems.append(f'Offline Tory button did not open #askpanel at width {width}')
            elif not page.locator('#ask-thread .tory-ff-card').count():
                problems.append(f'Offline Tory did not show opening fun facts at width {width}')
            page.close()

        # 5. HTTP-mocked /api/auth/me, signout, Tory online askEnabled, and deep-link preservation
        auth_state = {'pid': None, 'delay': 0.0}
        class _QuietHandler(http.server.SimpleHTTPRequestHandler):
            def log_message(self, format, *args):
                pass
            def do_GET(self):
                if self.path.startswith('/api/auth/me'):
                    if auth_state['delay']:
                        import time
                        time.sleep(auth_state['delay'])
                    body = json.dumps({'authEnabled': True, 'askEnabled': True, 'email': 'relative@example.com', 'pid': auth_state['pid']}).encode('utf-8')
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path.startswith('/login.html'):
                    body = b'<!doctype html><html><body>login</body></html>'
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/html')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                super().do_GET()
            def do_POST(self):
                if self.path.startswith('/api/auth/logout'):
                    body = b'{"ok":true}'
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_error(404)
        handler = functools.partial(_QuietHandler, directory=str(public))
        httpd = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            ctx = browser.new_context(viewport={'width': 1280, 'height': 800}, reduced_motion='reduce')
            apage = ctx.new_page()
            apage.on('pageerror', lambda e: problems.append(f'http auth page error: {e}'))
            base_http = f'http://127.0.0.1:{port}/index.html'
            auth_candidates = [p['id'] for p in people if not is_child_person(p) and p.get('parents')]
            auth_id = ask_profile_id
            other_id = next((pid for pid in auth_candidates if pid != auth_id), auth_id)
            auth_state['pid'] = auth_id

            # 5a. Fresh login applies d.pid without writing ft_me and reveals #me-auth + #me-story
            apage.goto(f'{base_http}#tree')
            apage.wait_for_function("pid => typeof me !== 'undefined' && authPid === pid", arg=auth_id)
            if apage.evaluate("() => me") != auth_id:
                problems.append(f"HTTP /api/auth/me did not set me={auth_id!r}")
            if apage.evaluate("() => localStorage.getItem('ft_me')") is not None:
                problems.append("HTTP /api/auth/me auto-login persisted ft_me to localStorage")
            if apage.evaluate("() => document.getElementById('welcome').classList.contains('on')"):
                apage.click('#welcome-cta')
            apage.click('#mebtn')
            apage.wait_for_selector('#mepop.on')
            if apage.evaluate("() => document.getElementById('me-auth').hidden") or 'relative@example.com' not in apage.locator('#me-email').inner_text():
                problems.append("HTTP /api/auth/me did not show #me-auth email in #mepop")
            if apage.evaluate("() => document.getElementById('me-story').hidden"):
                problems.append("HTTP /api/auth/me did not show #me-story shortcut in #mepop")
            apage.keyboard.press('Escape')

            # 5b. Deep-link #tree/<other>?focus=<other> preserved across /api/auth/me + online Tory profile handoff
            if other_id != auth_id:
                apage.goto(f'{base_http}#tree/{other_id}?focus={other_id}')
                apage.wait_for_function("pid => typeof authPid !== 'undefined' && authPid === pid", arg=auth_id)
                apage.wait_for_selector('#panel.on')
                if apage.evaluate("() => ({focus, sel})").get('focus') != other_id:
                    problems.append(f"HTTP /api/auth/me clobbered deep-linked focus={other_id!r}")
                apage.wait_for_selector('#panel [data-askp]')
                apage.click('#panel [data-askp]')
                apage.wait_for_selector('#askpanel.on')
                if not apage.locator('#ask-suggest [data-askq]').count():
                    problems.append('Online Tory from profile did not offer docked suggested questions')
                disc_h = apage.evaluate("() => { const el = document.querySelector('.ask-comp-foot'); return el ? el.getBoundingClientRect().height : 0; }")
                if not disc_h or disc_h > 28:
                    problems.append(f'Tory disclaimer below input is not a single line (height={disc_h})')
                apage.click('#ask-x')

                # 5c. ?me=<other> query param override not overwritten by /api/auth/me
                apage.goto(f'{base_http}?me={other_id}#tree')
                apage.wait_for_function("pid => typeof authPid !== 'undefined' && authPid === pid", arg=auth_id)
                if apage.evaluate("() => me") != other_id:
                    problems.append(f"HTTP /api/auth/me overwrote ?me={other_id!r} override")

            # 5d. Deep-link #overview?st=1&ch=<last_ch> preserved across delayed /api/auth/me without scroll drift
            last_ch = apage.evaluate("() => (STORY && STORY.chapters && STORY.chapters.length && STORY.chapters[STORY.chapters.length - 1].id) || null")
            if last_ch:
                auth_state['pid'] = other_id
                auth_state['delay'] = 0.3
                apage.goto(f'{base_http}?dl=1#overview?st=1&ch={last_ch}')
                apage.wait_for_function("pid => typeof authPid !== 'undefined' && authPid === pid", arg=other_id)
                apage.wait_for_selector('#v-story.on')
                apage.wait_for_timeout(900)
                if f'ch={last_ch}' not in apage.evaluate("() => location.hash"):
                    problems.append(f"HTTP delayed /api/auth/me dropped ch={last_ch!r} from #overview?st=1&ch=...")
                ch_pos = apage.evaluate("""cid => {
                    const el = document.getElementById('ch-' + cid), v = document.getElementById('v-story');
                    if (!el || !v) return null;
                    const r = el.getBoundingClientRect(), vr = v.getBoundingClientRect();
                    const atBottom = Math.abs(v.scrollHeight - v.clientHeight - v.scrollTop) <= 4;
                    return {top: r.top - vr.top, atBottom, book: storyView === 'book', bookCh: storyBookCh};
                }""", last_ch)
                max_top = 340 if (ch_pos and ch_pos.get('book')) else 160
                if not ch_pos or (ch_pos.get('book') and ch_pos.get('bookCh') != last_ch) or (not ch_pos['atBottom'] and (ch_pos['top'] < 0 or ch_pos['top'] > max_top)):
                    problems.append(f"HTTP delayed /api/auth/me drifted deep-link #ch-{last_ch}: {ch_pos}")
                auth_state['pid'] = auth_id
                auth_state['delay'] = 0.0

            # 5e. Sign out clears ft_me before redirecting to /login.html
            apage.evaluate("id => localStorage.setItem('ft_me', id)", other_id)
            apage.goto(f'{base_http}#tree')
            apage.reload()
            apage.wait_for_function("pid => typeof authPid !== 'undefined' && authPid === pid", arg=auth_id)
            apage.click('#mebtn')
            apage.wait_for_selector('#mepop.on')
            apage.click('#signout')
            apage.wait_for_url('**/login.html')
            if apage.evaluate("() => localStorage.getItem('ft_me')") is not None:
                problems.append("signout did not clear ft_me from localStorage")
            ctx.close()

            # 6. Exhaustive Then/Now Split-Wipe (Stories + Document Reader) & Historical Map Overlays on Desktop + Mobile
            # Data-agnostic: auto-discovers wipe chapters, compare[] annotations, and D.OV map overlays in any repo.
            for vp_name, vp_w, vp_h in (('desktop', 1280, 800), ('mobile', 390, 844)):
                wctx = browser.new_context(viewport={'width': vp_w, 'height': vp_h})
                wpage = wctx.new_page()
                wpage.on('pageerror', lambda e, vn=vp_name: problems.append(f'wipe/overlay {vn} pageerror: {e}'))
                wpage.goto(f'{base_http}#story')
                wpage.wait_for_selector('#story .st-book, #story .st-wrap', timeout=8000)
                wpage.evaluate("() => { const w = document.getElementById('welcome'); if (w) w.classList.remove('on'); }")

                caps = wpage.evaluate("""() => {
                    const chs = (typeof STORY !== 'undefined' && STORY && STORY.chapters) ? STORY.chapters : [];
                    const wipeCh = chs.find(c => (c.blocks || []).some(b => b && b.type === 'wipe'));
                    const ann = (typeof ANNOT !== 'undefined' && ANNOT) ? ANNOT : {};
                    const wipeDoc = Object.keys(ann).find(u => ann[u] && ann[u].wipe && ann[u].wipe.url) || null;
                    const cmpOnlyDoc = Object.keys(ann).find(u => ann[u] && Array.isArray(ann[u].compare) && ann[u].compare.length > 0 && !(ann[u].wipe && ann[u].wipe.url)) || null;
                    const ovs = (typeof OVS !== 'undefined' && Array.isArray(OVS)) ? OVS : [];
                    return { wipeChId: wipeCh ? wipeCh.id : null, wipeDoc, cmpOnlyDoc, hasOvs: ovs.length > 0, firstOvErr: ovs[0] && ovs[0].error_m ? ovs[0].error_m : null };
                }""")

                # 6a. Story Then/Now Split-Wipe (when repo has a wipe block)
                if caps.get('wipeChId'):
                    wpage.evaluate("cid => { if (typeof jumpToStoryCh === 'function') jumpToStoryCh(cid, false); }", caps['wipeChId'])
                    wpage.wait_for_selector('.st-wipe .wipe-frame', timeout=8000)
                    s_line = wpage.locator('.st-wipe .wipe-line').first
                    if s_line.get_attribute('aria-valuenow') != '50':
                        problems.append(f'wipe {vp_name}: expected initial aria-valuenow=50, got {s_line.get_attribute("aria-valuenow")}')
                    s_line.focus()
                    wpage.keyboard.press('ArrowRight')
                    if s_line.get_attribute('aria-valuenow') != '55':
                        problems.append(f'wipe {vp_name}: ArrowRight did not advance to 55 (got {s_line.get_attribute("aria-valuenow")})')
                    wpage.keyboard.press('Home')
                    if s_line.get_attribute('aria-valuenow') != '0':
                        problems.append(f'wipe {vp_name}: Home did not move to 0')
                    wpage.keyboard.press('End')
                    if s_line.get_attribute('aria-valuenow') != '100':
                        problems.append(f'wipe {vp_name}: End did not move to 100')
                    box = wpage.locator('.st-wipe .wipe-frame').first.bounding_box()
                    if not box or box['width'] < 200 or box['height'] < 120:
                        problems.append(f'wipe {vp_name}: degenerate wipe-frame box {box}')
                    else:
                        wpage.mouse.move(box['x'] + box['width'] * 0.5, box['y'] + box['height'] * 0.5)
                        wpage.mouse.down()
                        wpage.mouse.move(box['x'] + box['width'] * 0.25, box['y'] + box['height'] * 0.5)
                        wpage.mouse.up()
                        drag_val = int(s_line.get_attribute('aria-valuenow') or '50')
                        if not (15 <= drag_val <= 35):
                            problems.append(f'wipe {vp_name}: pointer drag expected ~25, got {drag_val}')
                    if vp_name == 'mobile':
                        ovf = wpage.evaluate('() => document.documentElement.scrollWidth - window.innerWidth')
                        if ovf > 2:
                            problems.append(f'wipe mobile: horizontal overflow {ovf}px in Stories')

                # 6b. Document Reader Then & Now: verify compare-only docs do NOT get wipe, while explicit ann.wipe docs DO
                if caps.get('cmpOnlyDoc'):
                    wpage.evaluate("u => openLbUrl(u)", caps['cmpOnlyDoc'])
                    wpage.wait_for_selector('#lb.on', timeout=6000)
                    if wpage.locator('#lb .lb-wipe-cta').count() > 0 or not wpage.locator('#lb-wipe-toggle').is_hidden():
                        problems.append(f'lb-wipe {vp_name}: compare-only doc {caps["cmpOnlyDoc"]} should not show wipe button')
                    wpage.keyboard.press('Escape')
                    wpage.wait_for_function("() => !document.getElementById('lb').classList.contains('on')")

                if caps.get('wipeDoc'):
                    wpage.evaluate("u => openLbUrl(u)", caps['wipeDoc'])
                    wpage.wait_for_selector('#lb.on .lb-wipe-cta', timeout=6000)
                    wpage.locator('#lb .lb-wipe-cta').first.click()
                    wpage.wait_for_selector('#lb.wiping #lb-wipe-line:not([hidden])', timeout=4000)
                    lb_line = wpage.locator('#lb-wipe-line')
                    lb_line.focus()
                    wpage.keyboard.press('ArrowLeft')
                    if lb_line.get_attribute('aria-valuenow') != '45':
                        problems.append(f'lb-wipe {vp_name}: ArrowLeft expected 45, got {lb_line.get_attribute("aria-valuenow")}')
                    wpage.click('#lb-wipe-x')
                    wpage.wait_for_function("() => !document.getElementById('lb').classList.contains('wiping')")
                    wpage.keyboard.press('Escape')
                    wpage.wait_for_function("() => !document.getElementById('lb').classList.contains('on')")

                # 6c. Georeferenced Historical Map Overlay (when repo defines map_overlays in site_rules.json)
                if caps.get('hasOvs'):
                    wpage.goto(f'{base_http}#places')
                    wpage.wait_for_selector('#map-cv', timeout=8000)
                    wpage.click('#moptbtn')
                    wpage.wait_for_selector('#mapopts.on #m-overlays button[data-mov]', timeout=5000)
                    wpage.locator('#m-overlays button[data-mov]').first.click()
                    wpage.wait_for_selector('#mapov-bar:not([hidden])', timeout=5000)
                    if caps.get('firstOvErr'):
                        err_txt = wpage.locator('#mapov-err').inner_text()
                        if not err_txt:
                            problems.append(f'map-overlay {vp_name}: expected LOOCV error badge, got empty')
                    wpage.locator('#mapov-pill button[data-movmode="wipe"]').click()
                    wpage.wait_for_selector('#map-wipe-line:not([hidden])', timeout=4000)
                    m_line = wpage.locator('#map-wipe-line')
                    m_line.focus()
                    wpage.keyboard.press('ArrowRight')
                    if m_line.get_attribute('aria-valuenow') != '55':
                        problems.append(f'map-overlay {vp_name}: Wipe ArrowRight expected 55, got {m_line.get_attribute("aria-valuenow")}')
                    if vp_name == 'mobile':
                        bar_box = wpage.locator('#mapov-bar').bounding_box()
                        if not bar_box or bar_box['x'] < 0 or bar_box['x'] + bar_box['width'] > vp_w + 2:
                            problems.append(f'map-overlay mobile: #mapov-bar overflows viewport {bar_box}')
                    wpage.click('#mapov-x')
                    wpage.wait_for_function("() => document.getElementById('mapov-bar').hidden")
                wctx.close()
        finally:
            httpd.shutdown()
            httpd.server_close()

        browser.close()

    print('\n'.join(problems) or 'smoke test passed')
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
