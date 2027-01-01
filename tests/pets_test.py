#!/usr/bin/env python3
"""Unit tests for optional pets.json pipeline, privacy rules, and Tory getPets()."""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ENGINE = pathlib.Path(__file__).resolve().parent.parent
DEMO = ENGINE / "demo"


def run_test():
    with tempfile.TemporaryDirectory(prefix="ft-pets-test-") as td:
        tmp = pathlib.Path(td)
        data_dir = tmp / "data"
        out_dir = tmp / "out"
        shutil.copytree(DEMO, data_dir)
        (out_dir / "api").mkdir(parents=True)

        # 1. Clean demo pets.json passes check_integrity and builds explorer.html + api/_tree_data.json
        r = subprocess.run(
            [sys.executable, str(ENGINE / "check_integrity.py"), "--data", str(data_dir)],
            capture_output=True, text=True
        )
        assert r.returncode == 0, f"check_integrity failed on demo with pets.json: {r.stdout}\n{r.stderr}"

        r = subprocess.run(
            [sys.executable, str(ENGINE / "explorer.py"), "--data", str(data_dir), "--out", str(out_dir)],
            capture_output=True, text=True
        )
        assert r.returncode == 0, f"explorer.py failed: {r.stdout}\n{r.stderr}"

        tree_data = json.loads((out_dir / "api" / "_tree_data.json").read_text(encoding="utf-8"))
        assert "PE" in tree_data and len(tree_data["PE"]) == 1, f"Expected 1 pet in _tree_data.json, got {tree_data.get('PE')}"
        pet = tree_data["PE"][0]
        assert pet["id"] == "pippin_alder"
        assert pet["n"] == "Pippin"
        assert pet["sp"] == "dog"
        assert set(pet["ow"]) == {"sam_alder", "elena_morales"}

        # 2. Verify api/_tree.js getPets() and getPerson().pets
        shutil.copy(ENGINE / "api" / "_tree.js", out_dir / "api" / "_tree.js")
        node_script = """
        const tree = require('./api/_tree.js');
        const p = tree.getPerson({ id: 'sam_alder' }, 'sam_alder', 'en');
        if (!p.pets || p.pets.length !== 1 || p.pets[0].id !== 'pippin_alder') {
          throw new Error('getPerson missing pets: ' + JSON.stringify(p.pets));
        }
        const all = tree.getPets({}, 'sam_alder', 'en');
        if (all.count !== 1 || all.pets[0].name !== 'Pippin') {
          throw new Error('getPets({}) failed: ' + JSON.stringify(all));
        }
        const bySp = tree.getPets({ species: 'cat' }, 'sam_alder', 'en');
        if (bySp.count !== 0) throw new Error('species filter failed');
        const byQ = tree.getPets({ query: 'beagle' }, 'sam_alder', 'es');
        if (byQ.count !== 1 || !byQ.pets[0].breed.includes('Beagle')) {
          throw new Error('query/es filter failed: ' + JSON.stringify(byQ));
        }
        console.log('NODE_PETS_OK');
        """
        r = subprocess.run(["node", "-e", node_script], cwd=out_dir, capture_output=True, text=True)
        assert r.returncode == 0 and "NODE_PETS_OK" in r.stdout, f"Node _tree.js pets test failed: {r.stdout}\n{r.stderr}"

        # 3. Verify privacy enforcement: under-13 owner & shows_child photo & living city leak
        bad_pets = [
            {
                "id": "bad_pet",
                "name": "Spot",
                "species": "dog",
                "owners": ["leo_alder", "sam_alder"],
                "place": "Boston, Massachusetts, United States",
                "photos": [
                    {"file": "documents/sample_child_photo.png", "caption": "With child", "shows_child": True}
                ],
                "sources": ["src_family_note"]
            }
        ]
        (data_dir / "pets.json").write_text(json.dumps(bad_pets), encoding="utf-8")

        # check_integrity must reject under-13 owner and living city leak
        r = subprocess.run(
            [sys.executable, str(ENGINE / "check_integrity.py"), "--data", str(data_dir)],
            capture_output=True, text=True
        )
        assert r.returncode != 0, "Expected check_integrity to reject under-13 owner / living city"
        assert "under-13 child 'leo_alder'" in r.stdout + r.stderr, f"Missing u13 error: {r.stdout}\n{r.stderr}"

        # explorer.py must still defensively strip u13 owner, strip living city, and exclude shows_child photo
        r = subprocess.run(
            [sys.executable, str(ENGINE / "explorer.py"), "--data", str(data_dir), "--out", str(out_dir)],
            capture_output=True, text=True
        )
        assert r.returncode == 0, f"explorer.py defensive build failed: {r.stderr}"
        td2 = json.loads((out_dir / "api" / "_tree_data.json").read_text(encoding="utf-8"))
        bp = td2["PE"][0]
        assert "leo_alder" not in bp["ow"], f"u13 owner leaked: {bp}"
        assert "Boston" not in bp.get("pl", ""), f"living city leaked: {bp}"
        assert not bp.get("med"), f"shows_child photo leaked: {bp}"
        cp_txt = (out_dir / "child_photos.txt").read_text(encoding="utf-8")
        assert "documents/sample_child_photo.png" in cp_txt, "shows_child pet photo missing from child_photos.txt"

    print("pets_test: ALL PASSED")


if __name__ == "__main__":
    run_test()
