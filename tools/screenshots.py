"""Rebuild docs/screenshots/ from the fictional demo family.

  python3 tools/screenshots.py        # needs: pip install playwright && playwright install chromium

Only ever uses demo/, so no real family can end up in a screenshot.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

ENGINE = pathlib.Path(__file__).resolve().parent.parent
OUT = ENGINE / "docs" / "screenshots"
SHOTS = [  # name, route, viewport, dark, steps
    ("fan-chart", "tree", (1360, 850), False, "layout:radial"),
    ("classic-tree", "tree", (1360, 850), False, "layout:tree"),
    ("profile", "tree/marco_rossi", (1360, 1000), False, ""),
    ("map", "places", (1360, 850), False, ""),
    ("records", "records", (1360, 850), False, ""),
    ("timeline", "timeline", (1360, 850), False, ""),
    ("overview", "overview", (1360, 1000), False, ""),
    ("story", "overview?st=1&ch=demo-crossing", (1360, 1180), False, ""),
    ("ask", "tree", (1360, 850), False, "ask"),
    ("dark-mode", "tree", (1360, 850), True, "layout:radial"),
    ("mobile", "tree/marco_rossi", (390, 844), False, ""),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        for script in ("build.py", "explorer.py"):
            subprocess.run([sys.executable, str(ENGINE / script), "--data", str(ENGINE / "demo"), "--out", t], check=True)
        shutil.copytree(ENGINE / "demo" / "documents", pathlib.Path(t) / "documents")
        url = (pathlib.Path(t) / "explorer.html").as_uri()
        with sync_playwright() as p:
            b = p.chromium.launch()
            for name, route, (w, h), dark, step in SHOTS:
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1.5, color_scheme="dark" if dark else "light", locale="en-US", reduced_motion="reduce")
                # Skip the first-visit welcome dialog, which would cover every shot
                ctx.add_init_script("try{Storage.prototype.getItem=(g=>function(k){return String(k).startsWith('ft_welcome_')?'1':g.call(this,k)})(Storage.prototype.getItem)}catch(e){}")
                page = ctx.new_page()
                page.goto(f"{url}#{route}")
                page.wait_for_timeout(900)
                if step.startswith("layout:"):
                    btn = page.locator(f'[data-layout="{step[7:]}"], [data-ly="{step[7:]}"]').first
                    if btn.count():
                        btn.evaluate("e => e.click()")
                if step == "ask":
                    page.click("#askbtn")
                page.wait_for_timeout(1200)
                page.screenshot(path=OUT / f"{name}.jpg", type="jpeg", quality=82)
                ctx.close()
            b.close()
    print("wrote", len(SHOTS), "screenshots to", OUT)


if __name__ == "__main__":
    main()
