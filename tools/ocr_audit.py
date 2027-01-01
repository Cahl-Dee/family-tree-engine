#!/usr/bin/env python3
"""Zero-dependency OCR/transcription diffing and chronological register order checks.

Catches silent LLM edits to names, dates, numbers, and inline uncertainty markers
([?word], [a|b], [illegible]) when cleaning raw OCR or proofreading transcripts,
and validates chronological monotonicity across sequential register entries.

Usage:
  python3 tools/ocr_audit.py changes RAW.txt CLEANED.txt
  python3 tools/ocr_audit.py order REGISTER_DATES.json
"""
from __future__ import annotations

import argparse
import difflib
import json
import pathlib
import re
import sys
from typing import Any

_UNCERTAIN_RE = re.compile(r"\[(?:\?[^\]]+|[^\]|]+\|[^\]]+|illegible)\]", re.I)
_TOKEN_RE = re.compile(r"\[(?:\?[^\]]+|[^\]|]+\|[^\]]+|illegible)\]|\S+", re.I)
_DIGIT_RE = re.compile(r"\d")
_WORD_EDGE_RE = re.compile(r"^[\W_]+|[\W_]+$", re.U)
_SENTENCE_END_RE = re.compile(r"[.!?][\"'”’)\]]*$")
_DATE_YMD_RE = re.compile(r"^(\d{4}|\?{4})(?:-(\d{1,2}|\?{2})(?:-(\d{1,2}|\?{2}))?)?$")


def _clean_word(tok: str) -> str:
    return _WORD_EDGE_RE.sub("", tok)


def _is_proper_noun_candidate(tok: str, prev_tok: str) -> bool:
    w = _clean_word(tok)
    if len(w) < 2 or not w[0].isupper():
        return False
    # If preceded by a clear sentence terminator (not a short abbreviation like "St." or "Mr."),
    # still flag ALL-CAPS or mid-word capitals, otherwise treat sentence-initial titlecase conservatively.
    if not prev_tok:
        return w.isupper()
    if _SENTENCE_END_RE.search(prev_tok):
        prev_core = _clean_word(prev_tok)
        if len(prev_core) > 3:
            return w.isupper()
    return True


def audit_ocr_changes(raw_text: str, cleaned_text: str) -> list[dict[str, Any]]:
    """Compare raw OCR/transcript text against a cleaned version and return risky factual changes.

    Flags any replacement, deletion, or insertion that alters:
    - Inline uncertainty markers ([?word], [a|b], [illegible])
    - Digits, dates, ages, or entry numbers
    - Capitalized proper nouns / surnames / place names
    """
    raw_toks = _TOKEN_RE.findall(raw_text or "")
    clean_toks = _TOKEN_RE.findall(cleaned_text or "")
    sm = difflib.SequenceMatcher(a=raw_toks, b=clean_toks, autojunk=False)
    findings: list[dict[str, Any]] = []

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        old_span = raw_toks[i1:i2]
        new_span = clean_toks[j1:j2]
        old_s = " ".join(old_span)
        new_s = " ".join(new_span)

        # Ignore pure punctuation/casing normalization on identical alphanumeric cores unless proper noun/number/uncertainty
        reasons: list[str] = []
        if any(_UNCERTAIN_RE.search(t) for t in old_span) or any(_UNCERTAIN_RE.search(t) for t in new_span):
            reasons.append("uncertainty_marker")
        if any(_DIGIT_RE.search(t) for t in old_span) or any(_DIGIT_RE.search(t) for t in new_span):
            old_digits = "".join(re.findall(r"\d+", old_s))
            new_digits = "".join(re.findall(r"\d+", new_s))
            if old_digits != new_digits:
                reasons.append("number_or_date")

        # Check capitalized proper-noun changes (ignoring pure trailing punctuation tweaks on same word)
        old_words = [_clean_word(t) for t in old_span if _clean_word(t)]
        new_words = [_clean_word(t) for t in new_span if _clean_word(t)]
        if [w.casefold() for w in old_words] != [w.casefold() for w in new_words]:
            prev_old = raw_toks[i1 - 1] if i1 > 0 else ""
            prev_new = clean_toks[j1 - 1] if j1 > 0 else ""
            if any(_is_proper_noun_candidate(t, prev_old if idx == 0 else old_span[idx - 1]) for idx, t in enumerate(old_span)) or any(
                _is_proper_noun_candidate(t, prev_new if idx == 0 else new_span[idx - 1]) for idx, t in enumerate(new_span)
            ):
                reasons.append("name_or_proper_noun")

        if reasons:
            findings.append({
                "op": tag,
                "reasons": reasons,
                "before": old_s,
                "after": new_s,
                "raw_index": i1,
                "cleaned_index": j1,
            })
    return findings


def _parse_partial_ymd(date_str: str) -> tuple[int | None, int | None, int | None] | None:
    m = _DATE_YMD_RE.match(str(date_str or "").strip())
    if not m:
        return None
    y = None if "?" in m.group(1) else int(m.group(1))
    mo = None if not m.group(2) or "?" in m.group(2) else int(m.group(2))
    d = None if not m.group(3) or "?" in m.group(3) else int(m.group(3))
    return (y, mo, d)


def _date_lt(a: tuple[int | None, int | None, int | None], b: tuple[int | None, int | None, int | None]) -> bool:
    """Return True if partial date `a` is strictly earlier than partial date `b`."""
    for x, y in zip(a, b):
        if x is None or y is None:
            return False
        if x != y:
            return x < y
    return False


def check_register_date_order(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate chronological monotonicity across sequential parish/civil register entries.

    Each entry is a dict with `date` (YYYY, YYYY-MM, or YYYY-MM-DD, with optional `?` wildcards)
    and optional `entry` (int/str entry number) or `page`.
    """
    issues: list[dict[str, Any]] = []
    prev_dt: tuple[int | None, int | None, int | None] | None = None
    prev_idx = -1
    prev_raw = ""
    for idx, item in enumerate(entries):
        raw_d = str(item.get("date") or "").strip()
        if not raw_d:
            continue
        parsed = _parse_partial_ymd(raw_d)
        if parsed is None:
            issues.append({"index": idx, "date": raw_d, "error": "unparseable_date"})
            continue
        if prev_dt is not None and _date_lt(parsed, prev_dt):
            issues.append({
                "index": idx,
                "date": raw_d,
                "prev_index": prev_idx,
                "prev_date": prev_raw,
                "error": "out_of_order",
            })
        else:
            prev_dt = parsed
            prev_idx = idx
            prev_raw = raw_d
    return issues


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ch = sub.add_parser("changes", help="Audit risky factual edits between raw OCR and cleaned text")
    p_ch.add_argument("raw_file", help="Path to raw OCR/transcript text file")
    p_ch.add_argument("cleaned_file", help="Path to cleaned text file")
    p_ch.add_argument("--json", action="store_true", help="Emit JSON output")

    p_ord = sub.add_parser("order", help="Validate chronological order of register entries JSON")
    p_ord.add_argument("entries_json", help="Path to JSON array of {date, entry?, page?}")
    p_ord.add_argument("--json", action="store_true", help="Emit JSON output")

    args = ap.parse_args()
    if args.cmd == "changes":
        raw_s = pathlib.Path(args.raw_file).read_text(encoding="utf-8")
        cln_s = pathlib.Path(args.cleaned_file).read_text(encoding="utf-8")
        hits = audit_ocr_changes(raw_s, cln_s)
        if args.json:
            print(json.dumps(hits, ensure_ascii=False, indent=2))
        elif not hits:
            print("OK: no risky changes to names, dates, numbers, or uncertainty markers.")
        else:
            for h in hits:
                print(f"[{','.join(h['reasons'])}] {h['op']}: {h['before']!r} -> {h['after']!r}")
        return 1 if hits else 0

    if args.cmd == "order":
        entries = json.loads(pathlib.Path(args.entries_json).read_text(encoding="utf-8"))
        issues = check_register_date_order(entries)
        if args.json:
            print(json.dumps(issues, ensure_ascii=False, indent=2))
        elif not issues:
            print(f"OK: {len(entries)} register entries are in chronological order.")
        else:
            for iss in issues:
                print(f"Entry {iss['index']} ({iss['date']}): {iss['error']}")
        return 1 if issues else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
