"""Privacy and injection regression tests on a deliberately hostile copy of the demo data."""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ENGINE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE))
from privacy_rules import living_place

RULES = {"extra_region_states": {"Mexico": ["Oaxaca"]}, "strip_cities_by_country": {"mexico": ["Puebla City"]}}
for given, want in {
    "Boston, Massachusetts, United States": "Massachusetts, United States",
    "Chicago, IL": "Illinois, United States",
    "Springfield, United States": "United States",
    "Madrid, Spain": "Spain",
    "Munich, Bavaria, Germany": "Bavaria, Germany",
    "Toronto, Canada": "Canada",
    "Toronto, Ontario, Canada": "Ontario, Canada",
    "Edinburgh, Scotland, United Kingdom": "Scotland, United Kingdom",
    "Oaxaca, Mexico": "Oaxaca, Mexico",
    "Tlaxcala, Mexico": "Mexico",
    "Oaxaca, Puebla City, Mexico": "Oaxaca, Mexico",
    "Cairo, Egypt": "Egypt",
    "Madrid": "",
    "Spain": "Spain",
    "": "",
}.items():
    got = living_place(given, RULES)
    assert got == want, f"{given!r}: got {got!r}, want {want!r}"

with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t)
    data, out = t / "data", t / "out"
    shutil.copytree(ENGINE / "demo", data)
    (out / "api").mkdir(parents=True)
    bad = '"><img src=x onerror="window.PWN=1">'
    people = json.loads((data / "people.json").read_text(encoding="utf-8"))
    for p in people:
        p["name"] += bad
        p["notes"] = [bad + "</script><script>window.PWN=1</script>", "[x](javascript:window.PWN=1)"]
        if p.get("living"):
            if not p.get("under13"):  # the build already refuses these fields on a child
                p["born"] = "7 July 1977"
                p["birthplace"] = "Leaktown, Spain"
                if p.get("education"):
                    p["education"][0]["school"] += bad
        else:
            p["birthplace"] = bad + ", Italy"
            p["other_names"] = [{"name": bad, "where": bad}]
    (data / "people.json").write_text(json.dumps(people), encoding="utf-8")
    site = json.loads((data / "site.json").read_text(encoding="utf-8"))
    for k, v in site.items():
        if isinstance(v, str):
            site[k] = v + bad
    (data / "site.json").write_text(json.dumps(site), encoding="utf-8")
    procs = [
        subprocess.Popen([sys.executable, str(ENGINE / script), "--data", str(data), "--out", str(out)], stdout=subprocess.DEVNULL)
        for script in ("build.py", "explorer.py")
    ]
    for proc in procs:
        assert proc.wait() == 0, "build/explorer failed in privacy_test"

    for f in ("explorer.html", "index.html", "api/_tree_data.json", "api/_annotations.json", "api/_stories.json", "api/_research.json"):
        s = (out / f).read_text(encoding="utf-8")
        assert "Leaktown" not in s, f"{f} shows a living person's town"
        assert not re.search(r"\b7 July 1977", s), f"{f} shows a living person's full birth date"
        assert not re.search(r"href=.?javascript:", s, re.I), f"{f} has a javascript: link"
    assert "<img src=x" not in (out / "index.html").read_text(encoding="utf-8")

    # Verify new API compiler invariants: ask_name, u13 flag, education, used-only S, deceased-only _annotations.json
    api_cfg = json.loads((out / "api" / "_config.json").read_text(encoding="utf-8"))
    assert api_cfg.get("ask_name") == "Tory", f"Expected default ask_name Tory, got {api_cfg.get('ask_name')!r}"
    api_td = json.loads((out / "api" / "_tree_data.json").read_text(encoding="utf-8"))
    for p in people:
        if p.get("under13"):
            assert api_td["N"][p["id"]].get("u13") == 1, f"u13 missing in api/_tree_data.json for {p['id']}"
    api_ann = json.loads((out / "api" / "_annotations.json").read_text(encoding="utf-8"))
    for doc_k, doc_v in api_ann.items():
        for pid in doc_v.get("people") or []:
            assert not api_td["N"].get(pid, {}).get("lv"), f"living person {pid} leaked in _annotations.json {doc_k}"
            assert not api_td["N"].get(pid, {}).get("u13"), f"u13 person {pid} leaked in _annotations.json {doc_k}"

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for f in ("explorer.html", "index.html", "login.html"):
            page = b.new_page(reduced_motion="reduce")
            page.goto((out / f).as_uri())
            if f == "explorer.html":
                for lang in ("en", "es"):
                    page.evaluate("l => { localStorage.setItem('ft_lang', l) }", lang)
                    page.reload()
                    for h in ["tree", "places", "timeline", "records", "overview"] + ["tree/" + p["id"] for p in people]:
                        page.evaluate("h => { location.hash = h }", h)
                        page.evaluate("() => new Promise(r => requestAnimationFrame(r))")
                        if h == "places":  # map previews and place cards are only built on demand
                            page.wait_for_function("() => typeof pins !== 'undefined' && pins.length > 0")
                            assert page.evaluate("pins.length") > 0
                            page.evaluate("pins.forEach((p, k) => showMapHover(k))")
                            page.evaluate("""() => {
                                document.querySelectorAll('.pin').forEach(e => e.dispatchEvent(new MouseEvent('click', {bubbles: true})));
                            }""")
                            page.evaluate("() => new Promise(r => requestAnimationFrame(r))")
                        assert not page.evaluate("window.PWN"), f"script injection on #{h} ({lang})"
                for p in people:
                    if p.get("under13"):
                        assert page.evaluate("id => Boolean(N[id] && N[id].u13 === 1 && _closeFamilyChapter(id) === null)", p["id"]), f"under13 {p['id']} not suppressed in story"
            page.evaluate("() => new Promise(r => requestAnimationFrame(r))")
            assert not page.evaluate("window.PWN"), f"script injection in {f}"

        # Verify default English-only build (no `languages` in site.json) hides all Spanish toggles
        out_en = out.parent / "out_en"
        out_en.mkdir()
        site_en = json.loads((data / "site.json").read_text(encoding="utf-8"))
        site_en.pop("languages", None)
        (data / "site.json").write_text(json.dumps(site_en), encoding="utf-8")
        assert subprocess.run(
            [sys.executable, str(ENGINE / "explorer.py"), "--data", str(data), "--out", str(out_en)],
            stdout=subprocess.DEVNULL,
        ).returncode == 0, "explorer.py failed for English-only build"

        p_exp = b.new_page(reduced_motion="reduce")
        p_exp.goto((out_en / "explorer.html").as_uri())
        p_exp.evaluate("() => localStorage.setItem('ft_lang', 'es')")
        p_exp.reload()
        p_exp.wait_for_selector("#welcome.on")
        assert p_exp.evaluate("() => document.documentElement.lang") == "en", "English-only build switched to es"
        assert p_exp.locator("#welcome-box .w-lang").count() == 0, "welcome modal showed language toggle when Spanish is off"
        p_exp.click("#welcome-cta")
        p_exp.click("#mebtn")
        p_exp.wait_for_selector("#mepop.on")
        assert not p_exp.locator("#og-lang").is_visible(), "As: menu showed language toggle when Spanish is off"

        p_log = b.new_page(reduced_motion="reduce")
        p_log.goto((out_en / "login.html").as_uri())
        p_log.evaluate("() => localStorage.setItem('ft_lang', 'es')")
        p_log.reload()
        assert p_log.evaluate("() => document.documentElement.lang") == "en", "English-only login.html switched to es"
        assert not p_log.locator("#langbtn").is_visible(), "login.html showed language toggle when Spanish is off"

        b.close()
print("privacy tests passed")
