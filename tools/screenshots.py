"""Rebuild docs/screenshots/ from the fictional demo family.

  python3 tools/screenshots.py        # needs: pip install playwright && playwright install chromium

Only ever uses demo/, so no real family can end up in a screenshot.
Mocked /api/auth/me and /api/ask responses are routed in-memory via Playwright
(no TCP socket or network needed) and contain strictly fictional demo/ data.
"""
import json
import mimetypes
import pathlib
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright

ENGINE = pathlib.Path(__file__).resolve().parent.parent
OUT = ENGINE / "docs" / "screenshots"
ORIGIN = "http://demo.local"

# Realistic SSE responses matching api/ask.js event schema, 100% fictional demo/ data.
MOCK_ASK = {
    "marco": {
        "steps": [
            {"id": "s1", "name": "get_person", "label": "Reading Marco Rossi's profile", "summary": "Naples, Italy -> Brooklyn, NY"},
            {"id": "s2", "name": "search_documents", "label": "Checking archived records", "summary": "1938 ship manifest & bakery sketch"},
        ],
        "text": (
            "[[marco_rossi|Marco Rossi]] (1920–1999) emigrated from Naples, Italy to Brooklyn in May 1938 at seventeen, "
            "listing his occupation as baker. After WWII service (1942–1945), he and [[giulia_ferrari|Giulia Ferrari]] "
            "opened **Rossi & Son Bakery** in 1946; their son [[nico_rossi|Nico Rossi]] later took over the ovens."
        ),
        "cards": [
            {
                "type": "map",
                "places": [
                    {
                        "label": "Naples",
                        "place": "Naples, Italy",
                        "ll": [40.852, 14.268],
                        "years": "1920–1938",
                        "kind": "born",
                        "personId": "marco_rossi",
                    },
                    {
                        "label": "Brooklyn",
                        "place": "Brooklyn, New York, United States",
                        "ll": [40.678, -73.944],
                        "years": "1938–1999",
                        "kind": "work",
                        "personId": "marco_rossi",
                    },
                ],
                "personId": "marco_rossi",
            },
            {
                "type": "doc",
                "doc_key": "documents/sample_manifest.png",
                "title": "1938 Ship Manifest — Marco Rossi",
                "date": "1938",
                "archive": "Synthetic Demo Archive, Naples to New York Passenger List",
                "snippet": "Lists Marco Rossi departing Naples bound for Brooklyn as a baker in 1938.",
                "box": [0.08, 0.36, 0.84, 0.14],
                "personId": "marco_rossi",
            },
        ],
        "sources": [
            {
                "id": "src_rossi_manifest",
                "title": "1938 Ship Manifest — Marco Rossi",
                "url": "documents/sample_manifest.png",
                "meta": "Naples to New York · 1938",
                "box": [0.08, 0.36, 0.84, 0.14],
            },
            {
                "id": "src_bakery_ad",
                "title": "Rossi & Son Bakery storefront sketch (c. 1952)",
                "url": "documents/sample_bakery_sketch.png",
                "meta": "Brooklyn · c. 1952",
            },
            {
                "id": "src_bakery_news",
                "title": "Brooklyn Neighborhood Courier: Rossi bakery feature (1971)",
                "url": "https://example.org/news/rossi-bakery-1971",
                "meta": "Newspaper · 1971",
            },
            {
                "id": "src_family_note",
                "title": "Demo family tree notes (synthetic example data)",
                "meta": "Family notes",
            },
        ],
        "followups": ["Where was Giulia Ferrari born?"],
    },
    "heinrich": {
        "steps": [
            {"id": "s1", "name": "get_document", "label": "Inspecting 1915 birth certificate", "summary": "Act No. 14, German civil register"},
            {"id": "s2", "name": "get_person", "label": "Checking Heinrich Alder's records", "summary": "Comparing 1915 birth act vs 1940 census"},
        ],
        "text": (
            "The civil birth act records [[heinrich_alder|Heinrich Alder]] as born **3 March 1915** in Munich, "
            "son of [[friedrich_alder|Friedrich Alder]] (currently marked **probable**). "
            "By the 1940 U.S. Census in Chicago he appears as **Henry Alder**, age 26 (c. 1914) — a one-year discrepancy with this primary birth record."
        ),
        "cards": [
            {
                "type": "doc",
                "doc_key": "documents/sample_birth_cert.png",
                "title": "1915 Civil Birth Certificate — Heinrich Alder",
                "date": "3 Mar 1915",
                "archive": "Synthetic Demo Archive, Civil Register 1915, Act No. 14",
                "snippet": "On 3 March 1915 was born Heinrich Alder, son of Friedrich Alder.",
                "box": [0.12, 0.22, 0.76, 0.18],
                "personId": "heinrich_alder",
            },
            {
                "type": "people",
                "items": ["heinrich_alder", "friedrich_alder", "anna_klein"],
            },
        ],
        "sources": [
            {
                "id": "src_sample_cert",
                "title": "1915 Civil Birth Certificate — Heinrich Alder",
                "url": "documents/sample_birth_cert.png",
                "meta": "Act No. 14 · 3 Mar 1915",
                "box": [0.12, 0.22, 0.76, 0.18],
            },
            {
                "id": "src_1940_census",
                "title": "1940 U.S. Federal Census, Cook County, IL",
                "url": "https://example.org/census/1940-alder",
                "meta": "Census · 1940",
            },
            {
                "id": "src_1950_census",
                "title": "1950 U.S. Federal Census — Alder household",
                "url": "documents/sample_census.png",
                "meta": "Chicago · 1950",
            },
        ],
        "followups": ["When did Heinrich move to Chicago?"],
    },
}


def sse_body(key: str) -> bytes:
    payload = MOCK_ASK[key]
    events = []
    for st in payload["steps"]:
        events.append({"type": "tool_start", "id": st["id"], "name": st["name"], "label": st["label"]})
        events.append({"type": "tool_done", "id": st["id"], "name": st["name"], "label": st["label"], "summary": st["summary"]})
    # Stream answer in a single smooth chunk for deterministic screenshot timing
    events.append({"type": "delta", "text": payload["text"]})
    events.append({"type": "cards", "items": payload["cards"]})
    events.append({"type": "sources", "items": payload["sources"]})
    events.append({"type": "followups", "items": payload["followups"]})
    events.append({"type": "done"})
    return "".join(f"data: {json.dumps(e, ensure_ascii=False)}\n\n" for e in events).encode("utf-8")


# (name, route, viewport, dark, rcues, lang, action)
HIGH_LEVEL_SHOTS = [
    ("fan-chart", "tree", (1360, 850), False, "off", "en", "layout:radial"),
    ("story", "story?ch=demo-crossing", (1360, 1140), False, "off", "en", "story-scroll"),
    ("classic-tree", "tree", (1360, 850), False, "off", "en", "classic-family"),
    ("profile", "tree/marco_rossi", (1360, 1000), False, "off", "en", ""),
    ("map", "places", (1360, 850), False, "off", "en", "map-world"),
    ("ask", "tree", (1360, 1240), False, "off", "en", "ask-marco"),
    ("records", "overview?tab=records", (1360, 900), False, "off", "en", ""),
    ("timeline", "timeline", (1360, 850), False, "off", "en", "timeline-events"),
    ("overview", "overview", (1360, 1000), False, "off", "en", ""),
    ("dark-mode", "tree", (1360, 850), True, "off", "en", "layout:radial"),
    ("mobile", "tree/marco_rossi", (390, 844), False, "off", "en", ""),
]

DETAIL_SHOTS = [
    ("tree-color-country", "tree?cb=country", (1360, 860), False, "off", "en", "layout:radial"),
    ("tree-color-career", "tree?cb=career", (1360, 860), False, "off", "en", "layout:radial"),
    ("careers-drawer", "tree?cb=career", (1360, 960), False, "off", "en", "careers-drawer"),
    ("story-book", "story?ch=demo-crossing", (1360, 920), False, "off", "en", "story-book"),
    ("document-reader", "overview?tab=records", (1360, 1060), False, "off", "en", "doc-birth-cert"),
    ("lightbox-headstone", "overview?tab=records", (1360, 900), False, "off", "en", "doc-headstone"),
    ("lightbox-drawing", "overview?tab=records", (1360, 900), False, "off", "en", "doc-bakery-sketch"),
    ("profile-life", "tree/arthur_alder?pt=life", (1360, 960), False, "off", "en", ""),
    ("places-pin-drawer", "places", (1360, 900), False, "off", "en", "pin-naples"),
    ("research-clues", "overview?tab=research", (1360, 920), False, "on", "en", ""),
    ("tory-fun-facts", "tree", (1360, 900), False, "off", "en", "tory-facts"),
    ("spanish-ui", "tree/marco_rossi", (1360, 960), False, "off", "es", "open-me"),
    ("multi-heritage", "tree/r_meenakshi?me=kiran_sandhu", (1360, 1000), False, "off", "en", "kin:ta"),
    ("kinship-words", "tree/vikram_sandhu?me=kiran_sandhu", (1360, 1000), False, "off", "en", "kin-menu:hi"),
    ("timeline-stories", "timeline?tlv=stories", (1360, 900), False, "off", "en", "timeline-stories"),
    ("ask-doc-handoff", "overview?tab=records", (1360, 1020), False, "off", "en", "ask-doc-heinrich"),
]


def make_router(root_dir: pathlib.Path, ask_enabled: bool = True):
    def handle(route):
        parsed = urlparse(route.request.url)
        path = unquote(parsed.path)
        if path == "/api/auth/me":
            body = json.dumps({
                "authEnabled": True,
                "askEnabled": ask_enabled,
                "email": "maya@example.com",
                "pid": "maya_alder",
            })
            route.fulfill(status=200, content_type="application/json", body=body)
            return
        if path == "/api/ask":
            raw = route.request.post_data or "{}"
            key = "heinrich" if ("birth certificate" in raw.lower() or "1915" in raw.lower() or "heinrich" in raw.lower()) else "marco"
            route.fulfill(
                status=200,
                headers={"Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-cache"},
                body=sse_body(key),
            )
            return
        rel = path.lstrip("/") or "explorer.html"
        fp = (root_dir / rel).resolve()
        try:
            fp.relative_to(root_dir.resolve())
        except ValueError:
            route.fulfill(status=403, body="forbidden")
            return
        if not fp.is_file():
            route.fulfill(status=404, body=f"not found: {rel}")
            return
        ct, _ = mimetypes.guess_type(str(fp))
        route.fulfill(status=200, content_type=ct or "application/octet-stream", body=fp.read_bytes())

    return handle


def run_action(page, action: str):
    if action.startswith("layout:"):
        ly = action.split(":", 1)[1]
        btn = page.locator(f'[data-layout="{ly}"], [data-ly="{ly}"]').first
        if btn.count():
            btn.evaluate("e => e.click()")
    elif action.startswith(("kin:", "kin-menu:")):
        kind, pack = action.split(":", 1)
        page.click("#mebtn")
        page.wait_for_selector("#mepop.on")
        page.click(f'#mepop [data-kin="{pack}"]')
        if kind == "kin":
            page.keyboard.press("Escape")
    elif action == "classic-family":
        btn = page.locator('[data-ly="tree"]').first
        if btn.count():
            btn.evaluate("e => e.click()")
        page.wait_for_timeout(450)
        page.evaluate("() => { if (typeof showFam !== 'undefined') { showFam = true; treeExp = null; treeDirty = true; drawTree(true); } }")
    elif action == "careers-drawer":
        btn = page.locator('[data-ly="radial"]').first
        if btn.count():
            btn.evaluate("e => e.click()")
        page.wait_for_timeout(300)
        browse = page.locator('#legend [data-flist^="careers"]').first
        if browse.count():
            browse.click()
        else:
            page.evaluate("() => openFactList('careers', typeof focus !== 'undefined' ? focus : 'maya_alder')")
        page.wait_for_selector("#panel.on")
    elif action == "story-scroll":
        btn = page.locator('#st-seg [data-stv="scroll"]').first
        if btn.count():
            btn.evaluate("e => e.click()")
    elif action == "story-book":
        btn = page.locator('#st-seg [data-stv="book"]').first
        if btn.count():
            btn.evaluate("e => e.click()")
        page.wait_for_timeout(400)
        nxt = page.locator('#story .st-bnav button.next, #story [data-bstep="1"]').first
        if nxt.count():
            nxt.evaluate("e => e.click()")
    elif action == "map-world":
        page.evaluate("() => { if (typeof setMapReg === 'function') setMapReg('World'); if (typeof fitMapPins === 'function') fitMapPins(false); }")
    elif action == "pin-naples":
        page.evaluate("() => { const idx = pins.findIndex(p => /naples/i.test(p.name) || (p.places || []).some(g => /naples/i.test(g.name))); if (idx >= 0) renderPinList(idx); }")
    elif action == "timeline-events":
        btn = page.locator('#timeline [data-tlv="events"]').first
        if btn.count():
            btn.evaluate("e => e.click()")
    elif action == "timeline-stories":
        btn = page.locator('#timeline [data-tlv="stories"]').first
        if btn.count():
            btn.evaluate("e => e.click()")
    elif action == "doc-birth-cert":
        page.evaluate("() => openLbUrl('documents/sample_birth_cert.png')")
        page.wait_for_selector("#lb.on")
        page.wait_for_timeout(350)
        co = page.locator("#lb-side .lb-co").first
        if co.count():
            co.click()
            page.wait_for_timeout(200)
            zr = page.locator("#lb-zr")
            if zr.count():
                zr.click()
    elif action == "doc-headstone":
        page.evaluate("() => openLbUrl('documents/sample_headstone_arthur.png')")
        page.wait_for_selector("#lb.on")
    elif action == "doc-bakery-sketch":
        page.evaluate("() => openLbUrl('documents/sample_bakery_sketch.png')")
        page.wait_for_selector("#lb.on")
    elif action == "open-me":
        page.click("#mebtn")
        page.wait_for_selector("#mepop.on")
    elif action == "tory-facts":
        page.click("#askbtn")
        page.wait_for_selector("#askpanel.on")
        page.wait_for_timeout(300)
        # Widen to showcase wide Tory layout + extra fun fact card
        exp = page.locator("#ask-expand")
        if exp.count():
            exp.click()
        page.wait_for_timeout(200)
        more = page.locator("#ask-suggest [data-ask-fact-more]")
        if more.count():
            more.first.click()
    elif action == "ask-marco":
        page.wait_for_function("() => typeof askEnabled !== 'undefined' && askEnabled")
        page.click("#askbtn")
        page.wait_for_selector("#askpanel.on")
        exp = page.locator("#ask-expand")
        if exp.count():
            exp.click()
        page.wait_for_timeout(150)
        page.fill("#ask-in", "Where did Marco Rossi emigrate from and settle?")
        page.click("#ask-send")
        page.wait_for_selector("#askpanel .rich-map-card", timeout=5000)
        page.wait_for_timeout(500)
        page.evaluate("() => { const l = document.getElementById('ask-log'); if (l) l.scrollTop = 0; const b = document.getElementById('ask-latest'); if (b) b.hidden = true; }")
    elif action == "ask-doc-heinrich":
        page.wait_for_function("() => typeof askEnabled !== 'undefined' && askEnabled")
        page.evaluate("() => openLbUrl('documents/sample_birth_cert.png')")
        page.wait_for_selector("#lb.on")
        page.wait_for_timeout(300)
        ask_doc = page.locator("#lb-side [data-ask-doc]").first
        if ask_doc.count():
            ask_doc.click()
        else:
            page.evaluate("() => askDocument('documents/sample_birth_cert.png')")
        page.wait_for_selector("#askpanel.on")
        exp = page.locator("#ask-expand")
        if exp.count():
            exp.click()
        page.wait_for_timeout(150)
        page.fill("#ask-in", "What does Heinrich Alder's 1915 birth certificate say?")
        page.click("#ask-send")
        page.wait_for_selector("#askpanel .rich-doc-card", timeout=5000)
        page.wait_for_timeout(450)
        tog = page.locator("#askpanel .src-tray-toggle").first
        if tog.count():
            tog.click()
            page.wait_for_timeout(200)
        page.evaluate("() => { const l = document.getElementById('ask-log'); if (l) l.scrollTop = 0; const b = document.getElementById('ask-latest'); if (b) b.hidden = true; }")


def main():
    only = set(sys.argv[1:])
    all_shots = HIGH_LEVEL_SHOTS + DETAIL_SHOTS
    if only:
        all_shots = [s for s in all_shots if s[0] in only]
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        t_path = pathlib.Path(t)
        for script in ("build.py", "explorer.py"):
            subprocess.run([sys.executable, str(ENGINE / script), "--data", str(ENGINE / "demo"), "--out", t], check=True)
        shutil.copytree(ENGINE / "demo" / "documents", t_path / "documents")
        demo_thumbs = ENGINE / "demo" / "thumbs"
        if demo_thumbs.is_dir():
            shutil.copytree(demo_thumbs, t_path / "thumbs")
        router = make_router(t_path, ask_enabled=True)
        with sync_playwright() as p:
            b = p.chromium.launch()
            for name, route, (w, h), dark, rcues, lang, action in all_shots:
                ctx = b.new_context(
                    viewport={"width": w, "height": h},
                    device_scale_factor=1.5,
                    color_scheme="dark" if dark else "light",
                    locale="es-ES" if lang == "es" else "en-US",
                    reduced_motion="reduce",
                )
                ctx.route(f"{ORIGIN}/**", router)
                ctx.route("https://**", lambda r: r.abort())
                # Pre-set welcome dismissed, research clues pref, and language
                ctx.add_init_script(f"""
                  try {{
                    localStorage.setItem('ft_lang', {json.dumps(lang)});
                    localStorage.setItem('ft_rcues', {json.dumps(rcues)});
                    const origGet = Storage.prototype.getItem;
                    Storage.prototype.getItem = function(k) {{
                      if (String(k).startsWith('ft_welcome_')) return '1';
                      return origGet.call(this, k);
                    }};
                  }} catch (e) {{}}
                """)
                page = ctx.new_page()
                page.set_default_timeout(10000)
                page.goto(f"{ORIGIN}/explorer.html#{route}", wait_until="domcontentloaded")
                page.wait_for_timeout(900)
                if action:
                    run_action(page, action)
                page.wait_for_timeout(900)
                if action in ("ask-marco", "ask-doc-heinrich"):
                    page.evaluate("() => { const l = document.getElementById('ask-log'); if (l) l.scrollTop = 0; const b = document.getElementById('ask-latest'); if (b) b.hidden = true; }")
                # Ensure visible images decoded with a hard timeout so lazy images never hang
                page.evaluate("() => Promise.race([Promise.all([...document.images].filter(i => i.loading !== 'lazy' && !i.complete).map(i => new Promise(r => { i.onload = i.onerror = r; }))), new Promise(r => setTimeout(r, 1500))])")
                page.screenshot(path=OUT / f"{name}.jpg", type="jpeg", quality=80)
                print(f"  wrote {name}.jpg", flush=True)
                ctx.close()
            b.close()
    print(f"wrote {len(all_shots)} screenshots to {OUT}")


if __name__ == "__main__":
    main()
