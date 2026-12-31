#!/usr/bin/env python3
"""Unit and integration tests for integrity_html.py and explorer.py D.A privacy filtering."""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

ENGINE = pathlib.Path(__file__).resolve().parent.parent
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

from integrity_html import verify_gedcom_privacy, verify_html_and_exports
from privacy_rules import load_site_and_rules


def _build_demo_to_tmp(root: pathlib.Path, *, include_vercel: bool = True) -> pathlib.Path:
    """Copy demo/ into root, sync engine runtime files, and build html + api + public/."""
    demo = ENGINE / "demo"
    subprocess.run(
        [sys.executable, str(ENGINE / "sync.py"), "--data", str(demo), "--out", str(root)],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    shutil.copytree(demo / "documents", root / "documents")
    if (demo / "thumbs").is_dir():
        shutil.copytree(demo / "thumbs", root / "thumbs")
    for fn in (
        "people.json",
        "sources.json",
        "site.json",
        "site_rules.json",
        "stories.json",
        "research_ledger.json",
        "maternal_ancestors.json",
    ):
        src = demo / fn
        if src.is_file():
            shutil.copy2(src, root / fn)
    shutil.copy2(ENGINE / "vercel.json", root / "vercel.json")
    if include_vercel:
        cmd = json.loads((root / "vercel.json").read_text(encoding="utf-8"))["buildCommand"]
        subprocess.run(cmd, shell=True, cwd=str(root), check=True, stdout=subprocess.DEVNULL)
    return root


def _replace_d_payload(html_path: pathlib.Path, mutate_fn) -> None:
    text = html_path.read_text(encoding="utf-8")
    idx = text.find("const D=")
    assert idx != -1
    brace = text.find("{", idx)
    payload, end = json.JSONDecoder().raw_decode(text, brace)
    mutate_fn(payload)
    new_json = (
        json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        .replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )
    html_path.write_text(text[:brace] + new_json + text[end:], encoding="utf-8")


def _extract_d_payload(html_path: pathlib.Path) -> dict:
    text = html_path.read_text(encoding="utf-8")
    idx = text.find("const D=")
    assert idx != -1
    brace = text.find("{", idx)
    payload, _ = json.JSONDecoder().raw_decode(text, brace)
    return payload


def test_clean_demo_build_and_speed() -> None:
    demo = ENGINE / "demo"
    with tempfile.TemporaryDirectory() as tmp:
        root = _build_demo_to_tmp(pathlib.Path(tmp))
        t0 = time.perf_counter()
        errs, targets = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        elapsed = time.perf_counter() - t0
        assert not errs, f"Clean demo build failed verify_html_and_exports: {errs}"
        assert elapsed < 1.0, f"verify_html_and_exports took {elapsed:.3f}s (>= 1.0s limit)"
        target_names = {pathlib.Path(t).name for t in targets}
        for expected in ("explorer.html", "index.html", "login.html", "child_photos.txt", "_tree_data.json", "_annotations.json", "_stories.json", "_research.json", "public"):
            assert expected in target_names, f"Missing target {expected!r} in {targets}"
    print(f"  clean demo build OK ({elapsed:.4f}s, {len(targets)} targets)")


def test_fail_closed_missing_targets() -> None:
    demo = ENGINE / "demo"
    with tempfile.TemporaryDirectory() as tmp:
        empty = pathlib.Path(tmp)
        errs, _ = verify_html_and_exports(demo, exports_dir=empty)
        assert errs and "Missing required compiled HTML target" in errs[0], f"Expected fail-closed error, got {errs}"


def test_leak_class_1_living_exact_dob() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        data = t / "data"
        out = t / "out"
        shutil.copytree(ENGINE / "demo", data)
        # Inject exact DOB into living person's source record to test source DOB propagation checks
        people = json.loads((data / "people.json").read_text(encoding="utf-8"))
        for p in people:
            if p["id"] == "sam_alder":
                p["born"] = "7 July 1977"
        people.append({
            "id": "implicit_lv",
            "name": "Implicit Living",
            "gen": 2,
            "born": "14 May 1978",
            "parents": [],
            "spouses": [],
            "sources": ["src_family_note"],
        })
        (data / "people.json").write_text(json.dumps(people), encoding="utf-8")
        (out / "api").mkdir(parents=True)
        for script in ("build.py", "explorer.py"):
            subprocess.run([sys.executable, str(ENGINE / script), "--data", str(data), "--out", str(out)], check=True, stdout=subprocess.DEVNULL)

        # Clean compiler output should pass even with exact DOB in people.json (explorer strips it)
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert not errs, f"Unexpected errors before leak injection: {errs}"

        # Case 1a: exact DOB in D.N[living].bd, bt (English + Spanish), and numeric DOB in notes
        exp = out / "explorer.html"
        orig_exp = exp.read_text(encoding="utf-8")
        _replace_d_payload(
            exp,
            lambda d: d["N"]["sam_alder"].update(
                {"bd": "7 July 1977", "bt": "14 de mayo de 1978", "no": ["Born 05/14/1978."]}
            ),
        )
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert any("bd" in e and "sam_alder" in e for e in errs), f"Missed bd leak: {errs}"
        assert any("bt" in e and "sam_alder" in e for e in errs), f"Missed Spanish bt leak: {errs}"
        assert any("05/14/1978" in e and "sam_alder" in e for e in errs), f"Missed numeric DOB leak: {errs}"
        exp.write_text(orig_exp, encoding="utf-8")

        # Case 1b: living source DOB propagated into D.ST, D.A, D.RQ, living-only D.S, api/_stories.json, index.html
        _replace_d_payload(
            exp,
            lambda d: (
                d["ST"]["chapters"][0]["blocks"].append({"type": "p", "en": "Born May 14, 1978.", "es": ""}),
                d["A"]["documents/sample_manifest.png"]["summary"].update({"en": "Ref 7 July 1977"}),
                next(iter(d["RQ"].values())).update({"sum": "Checked 14 May 1978"}),
                d["S"]["src_sam_profile"].update({"t": "Bio 7 July 1977"}),
            ),
        )
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert any("D.ST" in e and "exact DOB" in e for e in errs), f"Missed DOB leak in D.ST: {errs}"
        assert any("D.A" in e and "exact DOB" in e for e in errs), f"Missed DOB leak in D.A: {errs}"
        assert any("D.RQ" in e and "exact DOB" in e for e in errs), f"Missed DOB leak in D.RQ: {errs}"
        assert any("D.S" in e and "src_sam_profile" in e for e in errs), f"Missed DOB leak in D.S: {errs}"
        exp.write_text(orig_exp, encoding="utf-8")

        # Case 1c: index.html living card DOB leak
        idx_p = out / "index.html"
        idx_orig = idx_p.read_text(encoding="utf-8")
        idx_p.write_text(
            idx_orig.replace("<summary>Sam Alder</summary>", "<summary>Sam Alder</summary><div>born: 7 July 1977</div>"),
            encoding="utf-8",
        )
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert any("index.html" in e and "Sam Alder" in e for e in errs), f"Missed index.html living DOB leak: {errs}"


def test_leak_class_2_living_precision_and_pii() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = _build_demo_to_tmp(pathlib.Path(tmp))
        demo = ENGINE / "demo"
        exp = root / "explorer.html"
        orig_exp = exp.read_text(encoding="utf-8")

        # Inject living town, death field, street/email/phone/zip/health, place_ll stripped town, private_archive
        _replace_d_payload(
            exp,
            lambda d: (
                d["N"]["elena_morales"].update(
                    {
                        "bp": "Austin, Texas, United States",
                        "pl": "Austin",
                        "dp": "Dallas, Texas, United States",
                        "no": ["Lives at 123 Main St, Austin, TX 78701 and call 512-555-0199 or elena@example.com, diabetes."],
                    }
                ),
                d["N"]["elena_morales"]["cr"][0].update({"place": "Austin, Texas, United States"}),
                d["place_ll"].update({"Austin, Texas, United States": [30.27, -97.74]}),
                d["ST"]["chapters"][0]["blocks"].append({"type": "p", "en": "Contact demo@example.com or private_archive/doc.pdf", "es": ""}),
            ),
        )
        errs, _ = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        assert any("elena_morales.bp" in e for e in errs), f"Missed bp precision leak: {errs}"
        assert any("elena_morales.pl" in e for e in errs), f"Missed pl precision leak: {errs}"
        assert any("elena_morales" in e and "'dp'" in e for e in errs), f"Missed dp leak: {errs}"
        assert any("cr[0].place" in e for e in errs), f"Missed career place leak: {errs}"
        assert any("email address" in e for e in errs), f"Missed email leak: {errs}"
        assert any("phone number" in e for e in errs), f"Missed phone leak: {errs}"
        assert any("ZIP code" in e for e in errs), f"Missed ZIP leak: {errs}"
        assert any("street address" in e for e in errs), f"Missed street leak: {errs}"
        assert any("health/medical" in e for e in errs), f"Missed health leak: {errs}"
        assert any("place_ll" in e and "Austin" in e for e in errs), f"Missed place_ll living-only town leak: {errs}"
        assert any("private_archive" in e for e in errs), f"Missed private_archive leak: {errs}"
        exp.write_text(orig_exp, encoding="utf-8")

        # index.html living card with <div class=s> note
        idx_p = root / "index.html"
        idx_p.write_text(
            idx_p.read_text(encoding="utf-8").replace(
                "<summary>Maya Alder</summary>",
                "<summary>Maya Alder</summary><div class=s>Private note</div>",
            ),
            encoding="utf-8",
        )
        errs, _ = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        assert any("index.html" in e and "Maya Alder" in e for e in errs), f"Missed index.html living note leak: {errs}"


def test_leak_class_3_under13_zero_leak() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = _build_demo_to_tmp(pathlib.Path(tmp))
        demo = ENGINE / "demo"
        exp = root / "explorer.html"
        orig_exp = exp.read_text(encoding="utf-8")

        # 3a: leak fields in D.N[leo_alder], child photo in D.G/D.TH, raw child id in D.ST/D.RQ
        _replace_d_payload(
            exp,
            lambda d: (
                d["N"]["leo_alder"].update({"img": "documents/sample_child_photo.png", "bt": "2018", "x": "m"}),
                d["G"].append({"u": "documents/sample_child_photo.png", "t": "Child", "k": "photo", "i": "leo_alder"}),
                d["TH"].append("documents/sample_child_photo.png"),
                d["ST"]["chapters"][0].update({"branch_person": "leo_alder"}),
                d["RQ"].update({"leo_alder": {"st": "exh", "sum": "bad"}}),
            ),
        )
        errs, _ = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        assert any("leo_alder" in e and "'img'" in e for e in errs), f"Missed child img leak: {errs}"
        assert any("leo_alder" in e and "'bt'" in e for e in errs), f"Missed child bt leak: {errs}"
        assert any("leo_alder" in e and "'x'" in e for e in errs), f"Missed child sex leak: {errs}"
        assert any("D.G" in e and "sample_child_photo.png" in e for e in errs), f"Missed D.G child photo leak: {errs}"
        assert any("D.TH" in e and "sample_child_photo.png" in e for e in errs), f"Missed D.TH child photo leak: {errs}"
        assert any("D.ST" in e and "leo_alder" in e for e in errs), f"Missed D.ST child id leak: {errs}"
        assert any("D.RQ" in e and "leo_alder" in e for e in errs), f"Missed D.RQ child id leak: {errs}"
        exp.write_text(orig_exp, encoding="utf-8")

        # 3b: child photo left on disk in public/
        leaked_pub = root / "public" / "documents" / "sample_child_photo.png"
        leaked_pub.write_bytes(b"fake")
        errs, _ = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        assert any("public" in e and "sample_child_photo.png" in e for e in errs), f"Missed public/ child photo leak: {errs}"
        leaked_pub.unlink()

        # 3c: missing from child_photos.txt
        (root / "child_photos.txt").write_text("", encoding="utf-8")
        errs, _ = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        assert any("child_photos.txt" in e and "sample_child_photo.png" in e for e in errs), f"Missed child_photos.txt check: {errs}"


def test_leak_class_4_annotations_and_explorer_fix() -> None:
    # 4a: Verify explorer.py excludes living, undated-death living, and under-13 from D.A (both person and people[])
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        data = t / "data"
        out = t / "out"
        shutil.copytree(ENGINE / "demo", data)
        (out / "api").mkdir(parents=True)

        # Add an undated-death Gen 3 person (classified living by is_living_privacy)
        people = json.loads((data / "people.json").read_text(encoding="utf-8"))
        people.append({
            "id": "undated_gen3",
            "name": "Undated Person",
            "gen": 3,
            "parents": [],
            "spouses": [],
            "sources": ["src_family_note"],
        })
        (data / "people.json").write_text(json.dumps(people), encoding="utf-8")

        anns = json.loads((data / "documents" / "annotations.json").read_text(encoding="utf-8"))
        # Inject living person via callouts[].people, undated_gen3 via callouts[].person, and leo_alder via people[]
        anns["documents/sample_birth_cert.png"]["callouts"][0]["people"] = ["sam_alder"]
        anns["documents/sample_manifest.png"]["callouts"][0]["person"] = "undated_gen3"
        anns["documents/sample_marriage.png"]["people"].append("leo_alder")
        (data / "documents" / "annotations.json").write_text(json.dumps(anns), encoding="utf-8")

        for script in ("build.py", "explorer.py"):
            subprocess.run([sys.executable, str(ENGINE / script), "--data", str(data), "--out", str(out)], check=True, stdout=subprocess.DEVNULL)

        d_payload = _extract_d_payload(out / "explorer.html")
        da = d_payload.get("A") or {}
        api_ann = json.loads((out / "api" / "_annotations.json").read_text(encoding="utf-8"))
        for key in ("documents/sample_birth_cert.png", "documents/sample_manifest.png", "documents/sample_marriage.png"):
            assert key not in da, f"explorer.py D.A failed to exclude living/u13 annotation {key}"
            assert key not in api_ann, f"explorer.py api/_annotations.json failed to exclude {key}"

        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert not errs, f"verify_html_and_exports failed after explorer.py annotation filtering: {errs}"

        # 4b: Verify verify_html_and_exports catches living/u13/unknown IDs if injected into D.A or api/_annotations.json
        _replace_d_payload(
            out / "explorer.html",
            lambda d: d["A"]["documents/sample_census.png"]["callouts"][0].update({"people": ["sam_alder"]}),
        )
        api_ann["documents/sample_census.png"]["people"].append("leo_alder")
        (out / "api" / "_annotations.json").write_text(json.dumps(api_ann), encoding="utf-8")
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert any("D.A" in e and "sam_alder" in e for e in errs), f"Missed D.A callouts[].people living leak: {errs}"
        assert any("_annotations.json" in e and "leo_alder" in e for e in errs), f"Missed api/_annotations.json u13 leak: {errs}"


def test_gedcom_privacy_gate() -> None:
    demo = ENGINE / "demo"
    _, rules = load_site_and_rules(demo)
    people = json.loads((demo / "people.json").read_text(encoding="utf-8"))
    sources = json.loads((demo / "sources.json").read_text(encoding="utf-8"))

    clean_ged = "\n".join([
        "0 HEAD",
        "1 GEDC",
        "2 VERS 7.0",
        "0 @I1@ INDI",
        "1 NAME Leo /Alder/",
        "1 FAMC @F1@",
        "0 @I2@ INDI",
        "1 NAME Elena /Morales/",
        "1 SEX F",
        "1 BIRT",
        "2 DATE 1980",
        "2 PLAC Texas, United States",
        "0 @I3@ INDI",
        "1 NAME Arthur /Alder/",
        "1 SEX M",
        "1 BIRT",
        "2 DATE 14 MAY 1948",
        "2 PLAC Chicago, Illinois, United States",
        "1 DEAT",
        "2 DATE 2019",
        "0 @F1@ FAM",
        "1 WIFE @I2@",
        "1 CHIL @I1@",
        "0 TRLR",
    ])
    errs = verify_gedcom_privacy(clean_ged, people, sources, rules)
    assert not errs, f"Clean GEDCOM failed verify_gedcom_privacy: {errs}"

    leaky_ged = "\n".join([
        "0 HEAD",
        "1 GEDC",
        "2 VERS 7.0",
        "0 @I1@ INDI",
        "1 NAME Leo /Alder/",
        "1 SEX M",
        "1 BIRT",
        "2 DATE 12 JUN 2018",
        "1 NOTE leo_alder photo documents/sample_child_photo.png",
        "0 @I2@ INDI",
        "1 NAME Elena /Morales/",
        "1 REFN elena_morales",
        "1 BIRT",
        "2 DATE 14 MAY 1980",
        "2 PLAC Austin, Texas, United States",
        "1 EMAIL elena@example.com",
        "1 PHON 512-555-0199",
        "0 TRLR",
    ])
    errs = verify_gedcom_privacy(leaky_ged, people, sources, rules)
    assert any("Under-13 INDI @I1@" in e and "BIRT" in e for e in errs), f"Missed under-13 BIRT in GEDCOM: {errs}"
    assert any("leo_alder" in e or "under-13 person id" in e for e in errs), f"Missed raw child id in GEDCOM: {errs}"
    assert any("sample_child_photo.png" in e for e in errs), f"Missed child photo in GEDCOM: {errs}"
    assert any("BIRT.DATE" in e and "elena_morales" in e for e in errs), f"Missed living DOB in GEDCOM: {errs}"
    assert any("BIRT.PLAC" in e and "Austin" in e for e in errs), f"Missed living town in GEDCOM: {errs}"
    assert any("REFN" in e and "elena_morales" in e for e in errs), f"Missed living REFN in GEDCOM: {errs}"
    assert any("email address" in e for e in errs), f"Missed email in GEDCOM: {errs}"
    assert any("phone number" in e for e in errs), f"Missed phone in GEDCOM: {errs}"

    # Verify auto-discovered *.ged via verify_html_and_exports
    with tempfile.TemporaryDirectory() as tmp:
        root = _build_demo_to_tmp(pathlib.Path(tmp))
        ged_file = root / "tree.ged"
        ged_file.write_text(leaky_ged, encoding="utf-8")
        errs, targets = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        assert str(ged_file.resolve()) in targets, f"Auto-discovered GEDCOM not in targets: {targets}"
        assert any("tree.ged" in e for e in errs), f"Auto-discovered GEDCOM leaks missed: {errs}"


def test_gate2_regressions() -> None:
    # 1. Cross-format living exact DOBs (ISO -> MDY/ES/numeric, DMY -> ES/ISO)
    with tempfile.TemporaryDirectory() as tmp:
        t = pathlib.Path(tmp)
        data = t / "data"
        out = t / "out"
        shutil.copytree(ENGINE / "demo", data)
        people = json.loads((data / "people.json").read_text(encoding="utf-8"))
        for p in people:
            if p["id"] == "elena_morales":
                p["born"] = "1980-05-14"
                p["ev"] = [{"type": "Residence", "date": "2020", "place": "Spokane, Washington, United States"}]
        people.append({
            "id": "dmy_living",
            "name": "Dmy Living",
            "gen": 2,
            "born": "14 May 1981",
            "parents": [],
            "spouses": [],
            "sources": ["src_family_note"],
        })
        (data / "people.json").write_text(json.dumps(people), encoding="utf-8")
        (out / "api").mkdir(parents=True)
        for script in ("build.py", "explorer.py"):
            subprocess.run([sys.executable, str(ENGINE / script), "--data", str(data), "--out", str(out)], check=True, stdout=subprocess.DEVNULL)

        exp = out / "explorer.html"
        orig_exp = exp.read_text(encoding="utf-8")
        _replace_d_payload(
            exp,
            lambda d: (
                d["ST"]["chapters"][0]["blocks"].append({"type": "p", "en": "Special arrival on May 14, 1980.", "es": "Evento del 14 de mayo de 1981."}),
                d["ST"]["chapters"][1]["blocks"].append({"type": "p", "en": "ISO 1981-05-14 and num 14/05/1980", "es": ""}),
            ),
        )
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert sum("D.ST" in e and "exact DOB" in e for e in errs) >= 3, f"Missed cross-format DOB leaks: {errs}"
        exp.write_text(orig_exp, encoding="utf-8")

        # 2. Under-13 derived thumbnail path (thumbs/documents/sample_child_photo.jpg)
        child_thumb = "thumbs/documents/sample_child_photo.jpg"
        _replace_d_payload(
            exp,
            lambda d: (
                d["TH"].append(child_thumb),
                d["G"].append({"u": child_thumb, "t": "Thumb", "k": "photo", "i": "arthur_alder"}),
                d["N"]["arthur_alder"].update({"img": child_thumb}),
                d["S"]["src_family_note"].update({"l": [child_thumb]}),
                d["ST"]["timeline"][0].update({"image": child_thumb}),
            ),
        )
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert any("D.TH" in e and child_thumb in e for e in errs), f"Missed child thumb in D.TH: {errs}"
        assert any("D.G" in e and child_thumb in e for e in errs), f"Missed child thumb in D.G: {errs}"
        assert any("D.N" in e and child_thumb in e for e in errs), f"Missed child thumb in D.N: {errs}"
        assert any("D.S" in e and child_thumb in e for e in errs), f"Missed child thumb in D.S: {errs}"
        assert any("D.ST" in e and child_thumb in e for e in errs), f"Missed child thumb in D.ST: {errs}"
        exp.write_text(orig_exp, encoding="utf-8")

        # 5. Living ev stripped town leaked in D.N[living].no and D.place_ll
        _replace_d_payload(
            exp,
            lambda d: (
                d["N"]["elena_morales"].update({"no": ["Visited Spokane later."]}),
                d["place_ll"].update({"Spokane, Washington, United States": [47.66, -117.43]}),
            ),
        )
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert any("elena_morales.no[0]" in e and "stripped town" in e for e in errs), f"Missed living ev stripped town in D.N: {errs}"
        assert any("place_ll" in e and "Spokane" in e for e in errs), f"Missed living ev stripped town in place_ll: {errs}"
        exp.write_text(orig_exp, encoding="utf-8")

        # 6. Deceased api/_tree_data.json N[pid].no leaks living exact DOB
        td_p = out / "api" / "_tree_data.json"
        td_obj = json.loads(td_p.read_text(encoding="utf-8"))
        td_obj["N"]["arthur_alder"]["no"] = ["Sister born 14 de mayo de 1980."]
        td_p.write_text(json.dumps(td_obj), encoding="utf-8")
        errs, _ = verify_html_and_exports(data, exports_dir=out)
        assert any("api/_tree_data.json:N" in e and "arthur_alder.no" in e for e in errs), f"Missed api/_tree_data.json relative-note DOB leak: {errs}"

    # 3 & 4. Non-UTF-8 (UTF-16 BOM, cp1252) + indented GEDCOM lines + 7.0/5.5.1 @@ unescaping
    demo = ENGINE / "demo"
    _, rules = load_site_and_rules(demo)
    people = json.loads((demo / "people.json").read_text(encoding="utf-8"))
    sources = json.loads((demo / "sources.json").read_text(encoding="utf-8"))

    indented_ged_v7 = "\n".join([
        "0 HEAD",
        "1 GEDC",
        "2 VERS 7.0",
        "  0 @I1@ INDI",
        "    1 NAME Leo /Alder/",
        "    1 BIRT",
        "      2 DATE 12 JUN 2018",
        "  0 @I2@ INDI",
        "    1 NAME Elena /Morales/",
        "    1 EMAIL leak@x.com",
        "0 TRLR",
    ])
    errs = verify_gedcom_privacy(indented_ged_v7, people, sources, rules)
    assert any("Under-13 INDI @I1@" in e and "BIRT" in e for e in errs), f"Missed indented under-13 BIRT: {errs}"
    assert any("Living INDI @I2@" in e and "EMAIL" in e for e in errs), f"Missed indented living EMAIL: {errs}"

    v551_escaped_email = "\n".join([
        "0 HEAD",
        "1 GEDC",
        "2 VERS 5.5.1",
        "1 CHAR ANSI",
        "0 @I2@ INDI",
        "1 NAME Elena /Morales/",
        "1 NOTE Contact leak@@x.com (José)",
        "0 TRLR",
    ])
    errs_551 = verify_gedcom_privacy(v551_escaped_email, people, sources, rules)
    assert any("email address" in e for e in errs_551), f"Missed 5.5.1 escaped @@ email: {errs_551}"

    with tempfile.TemporaryDirectory() as tmp:
        root = _build_demo_to_tmp(pathlib.Path(tmp))
        utf16_ged = root / "utf16_leak.ged"
        utf16_ged.write_bytes(indented_ged_v7.encode("utf-16"))
        cp1252_ged = root / "cp1252_leak.ged"
        cp1252_ged.write_bytes(v551_escaped_email.encode("cp1252"))
        errs, targets = verify_html_and_exports(demo, exports_dir=root, public_dir=root / "public")
        assert str(utf16_ged.resolve()) in targets and str(cp1252_ged.resolve()) in targets
        assert any("utf16_leak.ged" in e and "email address" in e for e in errs), f"Missed UTF-16 GEDCOM leak: {errs}"
        assert any("cp1252_leak.ged" in e and "email address" in e for e in errs), f"Missed cp1252 GEDCOM leak: {errs}"


def main() -> None:
    test_clean_demo_build_and_speed()
    test_fail_closed_missing_targets()
    test_leak_class_1_living_exact_dob()
    test_leak_class_2_living_precision_and_pii()
    test_leak_class_3_under13_zero_leak()
    test_leak_class_4_annotations_and_explorer_fix()
    test_gedcom_privacy_gate()
    test_gate2_regressions()
    print("verify_html_test passed")


if __name__ == "__main__":
    main()
