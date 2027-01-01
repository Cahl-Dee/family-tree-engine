"""Tests for opt-in Spanish translation (`languages` in site.json)."""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ENGINE = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

from privacy_rules import site_languages, spanish_enabled
import story_check


def test_site_languages_helpers():
    assert site_languages(None) == ["en"]
    assert site_languages({}) == ["en"]
    assert site_languages({"languages": []}) == ["en"]
    assert site_languages({"languages": ["en"]}) == ["en"]
    assert site_languages({"languages": ["en", "es"]}) == ["en", "es"]
    assert site_languages({"languages": ["ES", "en", "fr"]}) == ["en", "es"]
    assert spanish_enabled(None) is False
    assert spanish_enabled({}) is False
    assert spanish_enabled({"languages": ["en"]}) is False
    assert spanish_enabled({"languages": ["en", "es"]}) is True


def _strip_es_from_stories(stories):
    """Return a copy of stories.json with all Spanish (`es`) fields removed."""
    st = json.loads(json.dumps(stories))
    for k in ("title", "subtitle"):
        if isinstance(st.get(k), dict):
            st[k].pop("es", None)
    for ch in st.get("chapters") or []:
        for k in ("title", "subtitle", "ask_prompt"):
            if isinstance(ch.get(k), dict):
                ch[k].pop("es", None)
        for rval in (ch.get("tree_roles") or {}).values():
            if isinstance(rval, dict):
                rval.pop("es", None)
        for b in ch.get("blocks") or []:
            b.pop("es", None)
            if isinstance(b.get("caption"), dict):
                b["caption"].pop("es", None)
            if isinstance(b.get("title"), dict):
                b["title"].pop("es", None)
    for ti in st.get("timeline") or []:
        for k in ("title", "body"):
            if isinstance(ti.get(k), dict):
                ti[k].pop("es", None)
    return st


def test_story_check_and_build_modes():
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        data = tmp / "data"
        out_en = tmp / "out_en"
        out_es = tmp / "out_es"
        shutil.copytree(ENGINE / "demo", data)

        # Strip `es` from stories.json and careers[].story
        stories_path = data / "stories.json"
        stories_en = _strip_es_from_stories(json.loads(stories_path.read_text(encoding="utf-8")))
        stories_path.write_text(json.dumps(stories_en), encoding="utf-8")

        people_path = data / "people.json"
        people = json.loads(people_path.read_text(encoding="utf-8"))
        for p in people:
            for c in p.get("careers") or []:
                if isinstance(c.get("story"), dict):
                    c["story"].pop("es", None)
        people_path.write_text(json.dumps(people), encoding="utf-8")

        # 1. Default site.json (no `languages` key): Spanish is OFF
        site_path = data / "site.json"
        site = json.loads(site_path.read_text(encoding="utf-8"))
        site.pop("languages", None)
        site.pop("welcome", None)
        site.pop("launch", None)
        site_path.write_text(json.dumps(site), encoding="utf-8")

        errs_en = story_check.check(data)
        assert not errs_en, f"English-only stories should pass by default, got: {errs_en}"

        p_en = subprocess.run(
            [sys.executable, str(ENGINE / "explorer.py"), "--data", str(data), "--out", str(out_en)],
            capture_output=True,
            text=True,
        )
        assert p_en.returncode == 0, p_en.stderr
        html_en = (out_en / "explorer.html").read_text(encoding="utf-8")
        login_en = (out_en / "login.html").read_text(encoding="utf-8")
        assert '"es":false' in html_en, "explorer.html should set C.es=false by default"
        assert "or switch languages" not in html_en, "English-only welcome copy should not mention switching languages"
        assert "const HAS_ES=false;" in login_en, "login.html should set HAS_ES=false by default"

        # 2. Opt-in `"languages": ["en", "es"]`: Spanish is ON
        site["languages"] = ["en", "es"]
        site_path.write_text(json.dumps(site), encoding="utf-8")

        errs_es = story_check.check(data)
        assert any("both English and Spanish" in e for e in errs_es), (
            f"Spanish-enabled site should require Spanish in stories.json, got: {errs_es}"
        )

        p_es = subprocess.run(
            [sys.executable, str(ENGINE / "explorer.py"), "--data", str(data), "--out", str(out_es)],
            capture_output=True,
            text=True,
        )
        assert p_es.returncode == 0, p_es.stderr
        html_es = (out_es / "explorer.html").read_text(encoding="utf-8")
        login_es = (out_es / "login.html").read_text(encoding="utf-8")
        assert '"es":true' in html_es, "explorer.html should set C.es=true when languages includes es"
        assert "or switch languages" in html_es, "Bilingual welcome copy should mention switching languages"
        assert "const HAS_ES=true;" in login_es, "login.html should set HAS_ES=true when languages includes es"


if __name__ == "__main__":
    test_site_languages_helpers()
    test_story_check_and_build_modes()
    print("languages tests passed")
