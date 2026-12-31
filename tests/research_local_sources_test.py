#!/usr/bin/env python3
"""Regression tests for indexed local sources and audit diagnostics."""
import json
import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ENGINE = pathlib.Path(__file__).resolve().parent.parent


class LocalSourcesTest(unittest.TestCase):
    def test_archived_sources_and_broken_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "documents").mkdir()
            for name in ("external.jpg", "url.jpg", "both.jpg"):
                (root / "documents" / name).write_bytes(b"synthetic")
            people = [
                {"id": "root", "name": "Root Example", "parents": [{"id": "ancestor", "status": "confirmed"}], "sources": ["plain"]},
                {"id": "ancestor", "name": "Ancestor Example", "sources": ["external"]},
            ]
            sources = {
                "external": {"title": "External with scan", "url": "https://example.com/record", "local_file": "documents/external.jpg"},
                "url": {"title": "Local URL", "url": "documents/url.jpg"},
                "both": {"title": "Broken URL and existing scan", "url": "documents/missing-url.jpg", "local_file": "documents/both.jpg"},
                "reverse": {"title": "Existing URL and broken scan", "url": "documents/url.jpg", "local_file": "documents/other-missing.jpg"},
                "missing": {"title": "Missing scan", "url": "https://example.com/missing", "local_file": "documents/missing.jpg"},
                "unsafe": {"title": "Unsafe scan", "url": "https://example.com/unsafe", "local_file": "documents/../outside.jpg"},
                "plain": {"title": "External only", "url": "https://example.com/plain"},
            }
            (root / "people.json").write_text(json.dumps(people))
            (root / "sources.json").write_text(json.dumps(sources))
            env = {**os.environ, "FAMILY_TREE_DATA": str(root)}

            def run(*args):
                return subprocess.run([sys.executable, str(ENGINE / "research.py"), *args], env=env, text=True, capture_output=True)

            stats = run("stats")
            self.assertEqual(stats.returncode, 0, stats.stderr)
            self.assertRegex(stats.stdout, r"Zero local archived scans\s*:\s*0 / 1")
            with sqlite3.connect(root / "research.db") as con:
                rows = dict(con.execute("SELECT id, is_local FROM sources"))
                self.assertEqual(rows, {"external": 1, "url": 1, "both": 1, "reverse": 1, "missing": 0, "unsafe": 0, "plain": 0})
                refs = dict(con.execute("SELECT path, is_referenced FROM local_files"))
                self.assertEqual(refs["documents/external.jpg"], 1)
                self.assertEqual(refs["documents/url.jpg"], 1)
                self.assertEqual(refs["documents/both.jpg"], 1)
                self.assertEqual(con.execute("SELECT local_source_count FROM people WHERE id='ancestor'").fetchone()[0], 1)
                con.execute("UPDATE meta SET val='5' WHERE key='__schema__'")
                con.commit()
            run("stats")
            with sqlite3.connect(root / "research.db") as con:
                self.assertEqual(con.execute("SELECT val FROM meta WHERE key='__schema__'").fetchone()[0], "6")
            audit = run("audit")
            self.assertNotEqual(audit.returncode, 0)
            for path in ("documents/missing-url.jpg", "documents/other-missing.jpg", "documents/missing.jpg", "documents/../outside.jpg"):
                self.assertIn(path, audit.stdout)


if __name__ == "__main__":
    unittest.main()
