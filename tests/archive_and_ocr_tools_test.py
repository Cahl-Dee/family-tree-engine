#!/usr/bin/env python3
"""Unit tests for tools/ocr_audit.py, tools/archive_apis.py, tools/refusals.py, tools/loc_archive_cli.py,
and research_ledger.json refusal/positive-control validation in check_integrity.py.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS_DIR = ENGINE_ROOT / "tools"
for p in (str(ENGINE_ROOT), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import archive_apis  # noqa: E402
import check_integrity as ci  # noqa: E402
import loc_archive_cli  # noqa: E402
import ocr_audit  # noqa: E402
import refusals  # noqa: E402


class TestOcrAudit(unittest.TestCase):
    def test_allows_punctuation_and_whitespace_cleanup(self) -> None:
        raw = "Born   at  Kampen ,   1882 ."
        cleaned = "Born at Kampen, 1882."
        self.assertEqual(ocr_audit.audit_ocr_changes(raw, cleaned), [])

    def test_catches_silent_surname_date_and_uncertainty_edits(self) -> None:
        raw = "Phillip [Dinkel|Dinkell], age 14, born in [?Kampen] on 1846."
        cleaned = "Phillip Dinkel, age 15, born in Kempen on 1847."
        hits = ocr_audit.audit_ocr_changes(raw, cleaned)
        reasons = {r for h in hits for r in h["reasons"]}
        self.assertIn("uncertainty_marker", reasons)
        self.assertIn("number_or_date", reasons)
        self.assertIn("name_or_proper_noun", reasons)

    def test_register_date_order_validation(self) -> None:
        ok = [
            {"date": "1882-01-05"},
            {"date": "1882-01-??"},
            {"date": "1882-02-10"},
            {"date": "1883-01-01"},
        ]
        self.assertEqual(ocr_audit.check_register_date_order(ok), [])

        bad = [
            {"date": "1882-03-10"},
            {"date": "1882-02-01"},
        ]
        issues = ocr_audit.check_register_date_order(bad)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["error"], "out_of_order")

    def test_cli_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = pathlib.Path(td)
            raw = t / "raw.txt"
            cln = t / "clean.txt"
            raw.write_text("John Miller born 1880\n", encoding="utf-8")
            cln.write_text("John Muller born 1880\n", encoding="utf-8")
            p = subprocess.run(
                [sys.executable, str(TOOLS_DIR / "ocr_audit.py"), "changes", str(raw), str(cln), "--json"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            self.assertEqual(p.returncode, 1)
            data = json.loads(p.stdout)
            self.assertTrue(any("name_or_proper_noun" in h["reasons"] for h in data))


class TestArchiveApisAndRefusals(unittest.TestCase):
    def test_refusal_classification(self) -> None:
        self.assertEqual(refusals.name(429, b""), "too-many")
        self.assertEqual(refusals.name(401, b""), "login")
        self.assertEqual(refusals.name(503, b""), "error")
        self.assertEqual(refusals.name(403, b"<html><title>Just a moment...</title></html>"), "captcha")
        self.assertEqual(refusals.name(200, b"<html><body>Normal search results</body></html>"), "")
        self.assertEqual(refusals.name(404, b"Not found"), "")

    def test_cloudfront_200_refusal_and_locked_breaker(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = pathlib.Path(td)
            now = [1_700_000_000.0]

            def fake_transport(url, *, method, headers, body, timeout):
                return 200, {"X-Cache": "Error from cloudfront"}, b"<html>Blocked</html>"

            client = archive_apis.PoliteApiClient(
                cache_dir=t / "cache",
                cwd=t,
                transport=fake_transport,
                clock=lambda: now[0],
                sleeper=lambda _: None,
            )
            with self.assertRaises(archive_apis.ArchiveApiError):
                client.request_json("https://catalog.archives.gov/api/v2/records/search?q=test")

            # Lock file created and breaker is open on next call
            self.assertTrue((t / "cache" / "host_state.lock").exists())
            with self.assertRaises(archive_apis.CircuitBreakerOpenError):
                client.request_json("https://catalog.archives.gov/api/v2/records/search?q=test")

    def test_monthly_quota_hard_stop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            t = pathlib.Path(td)
            now = 1_700_000_000.0
            self.assertEqual(archive_apis.count_request("nara", 2, now, cwd=t), 1)
            self.assertEqual(archive_apis.count_request("nara", 2, now, cwd=t), 2)
            with self.assertRaises(archive_apis.MonthlyLimitError):
                archive_apis.count_request("nara", 2, now, cwd=t)

    def test_loc_archive_cli_doctor_offline(self) -> None:
        p = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "loc_archive_cli.py"), "--help"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("sanborn", p.stdout)
        self.assertIn("american-stories", p.stdout)
        self.assertTrue(callable(loc_archive_cli.main))


class TestResearchLedgerRefusalGuard(unittest.TestCase):
    def test_refused_cannot_be_logged_as_not_found(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "research_ledger.json").write_text(
                json.dumps({
                    "negative_archives": [
                        {
                            "archive": "Example Archive",
                            "status": "not_found",
                            "reason": "HTTP 403 Forbidden Cloudflare Turnstile challenge",
                        },
                        {
                            "archive": "Valid Negative",
                            "status": "not_found",
                            "control": "Found John Smith 1880 in same collection",
                            "reason": "No matching entry in 1880-1885 register",
                        },
                        {
                            "archive": "Properly Refused",
                            "status": "refused",
                            "reason": "HTTP 429 rate-limited",
                        },
                    ]
                }),
                encoding="utf-8",
            )
            errors: list[str] = []
            warnings: list[str] = []
            ci._check_research_ledger(root, errors, warnings)
            self.assertEqual(len(errors), 1, errors)
            self.assertIn("status='not_found'", errors[0])
            self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
