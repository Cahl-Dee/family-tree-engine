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

    for f in ("explorer.html", "index.html", "api/_tree_data.json"):
        s = (out / f).read_text(encoding="utf-8")
        assert "Leaktown" not in s, f"{f} shows a living person's town"
        assert not re.search(r"\b7 July 1977", s), f"{f} shows a living person's full birth date"
        assert not re.search(r"href=.?javascript:", s, re.I), f"{f} has a javascript: link"
    assert "<img src=x" not in (out / "index.html").read_text(encoding="utf-8")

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
        b.close()
print("privacy tests passed")
