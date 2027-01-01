#!/usr/bin/env python3
"""Give a refusal its own name, so that nobody writes it down as "not found" (stdlib Python 3.10+).
Adapted from starl3xx/ethical-genealogy-agent-kit (MIT License).

A search that met a check for humans, a login page, "too many requests", a block page or a broken server got
no answer. It says nothing about the family. This file names six kinds of refusal, and finds the usual marks
of each one in an HTTP status and the first part of a page.

  captcha    a check for humans: "Just a moment...", Cloudflare, Anubis, Imperva, DataDome
  login      a login page, or HTTP 401
  too-many   too many requests: HTTP 429
  blocked    a block page: "Access Denied", HTTP 403 or 451
  error      the server failed: HTTP 5xx, or it took too long
  paywall    the page asks for payment: HTTP 402

  python3 tools/refusals.py --status 403 --body-file page.html      the kind, or that there is no mark
  python3 tools/coord.py log search ARCHIVE PLACE QUERY --result refused --kind captcha
  python3 tools/coord.py turn refused HOST --kind captcha

It finds marks and not reasons. A page without a mark can still be a refusal, so a clean result is no proof.
A real page can hold a mark too, such as a login link. So words count only in the title of a page, or in a
page with very little text. After a refusal, stop: try no other tool, browser or address. Give the search to
a person with `python3 tools/desk.py ask`.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

KINDS = {
    "captcha": "a check for humans",
    "login": "a login page",
    "too-many": "too many requests",
    "blocked": "a block page",
    "error": "a server error",
    "paywall": "a page that asks for payment",
}
LOOK = 60_000  # so much of a page is read
SHORT = 1_500  # a page with fewer letters than this has no list of results
STATUS = {401: "login", 402: "paywall", 403: "blocked", 407: "blocked", 408: "error", 451: "blocked"}

# For each kind: signs in the code of a page that only a refusal has, and words that a real page can hold too.
MARKS: list[tuple[str, re.Pattern[str] | None, re.Pattern[str]]] = [
    ("captcha", re.compile(r"cf-challenge|_cf_chl_opt|captcha-delivery\.com|px-captcha|anubis_challenge|incapsula incident id", re.I),
     re.compile(r"just a moment|attention required|captcha|challenges\.cloudflare\.com|not a (?:ro)?bot\b|are you (?:a )?(?:human|robot)|you are (?:a )?human|human verification"
                r"|security check|checking your browser|unusual traffic|pardon our interruption|press (?:& |&amp; |and )?hold|\banubis\b|_incapsula_resource|datadome"
                r"|javascript and cookies|even geduld|sicherheitsüberprüfung|kein roboter|geen robot", re.I)),
    ("too-many", None, re.compile(r"too many requests|rate limit|request limit|quota (?:has been )?exceeded|te veel (?:verzoeken|aanvragen)|zu viele anfragen", re.I)),
    ("login", None, re.compile(r"""type=["']?password|(?:sign|log) ?in to (?:continue|view|see|access|read)|please (?:sign|log) ?in|log ?in required|you must (?:be )?(?:sign|logg?)(?:ed)? ?in"""
                               r"|session (?:has )?expired|log in om|inloggen om|anmeldung erforderlich|bitte (?:melden sie sich an|anmelden)", re.I)),
    ("paywall", None, re.compile(r"subscribe to (?:view|continue|read|see|access)|subscription (?:is )?required|start (?:your|a) free trial|become a member to|upgrade to (?:view|see|access)"
                                 r"|payment required|alleen voor abonnees|nur für abonnenten", re.I)),
    ("blocked", re.compile(r"error code:? 10(?:06|07|08|10|12|15|20)\b|the requested url was rejected", re.I),
     re.compile(r"access (?:is |was |has been )?denied|forbidden|have been blocked|(?:is|was|been) (?:blocked|banned)|permission to access|request blocked"
                r"|toegang geweigerd|zugriff verweigert|zugang verweigert", re.I)),
    ("error", None, re.compile(r"\b50[0-4] (?:internal|bad|service|gateway)|error:? 50[0-4]\b|internal server error|bad gateway|service (?:is )?(?:temporarily )?unavailable|gateway time-?out|temporarily unavailable|an error (?:has )?occurred"
                               r"|serverfout|serverfehler", re.I)),
]


def in_page(body: bytes | str) -> str:
    """The kind of refusal that the first part of this page looks like, or nothing."""
    text = body[:LOOK].decode("utf-8", errors="replace") if isinstance(body, bytes) else body[:LOOK]
    title = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    seen = html.unescape(re.sub(r"<[^>]*>", " ", re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", text, flags=re.I | re.S)))
    short = len("".join(seen.split())) <= SHORT
    for kind, sure, words in MARKS:
        if sure and sure.search(text) or title and words.search(html.unescape(title[1])) or short and words.search(text):
            return kind
    return ""


def name(status: int | None = None, body: bytes | str = "") -> str:
    """The kind of refusal that this answer looks like, or nothing. The page says more than the status:
    HTTP 403 with a check for humans is a captcha. "No such page" (404, 410) is a wrong address and no refusal."""
    if status in (404, 410):
        return ""
    if status == 429:
        return "too-many"
    return in_page(body) or STATUS.get(status or 0, "error" if (status or 0) >= 500 else "")


def first_part(path: Path | str) -> bytes:
    """The part of a saved page that the check reads."""
    with open(path, "rb") as fh:
        return fh.read(LOOK)


def next_step(kind: str, site: str = "<site>") -> str:
    """What an agent does after a refusal."""
    return (f"Stop: try no other tool, browser or address. Tell the other agents: python3 tools/coord.py turn refused {site} --kind {kind}. "
            "Then give the search to a person: python3 tools/desk.py ask.")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--status", type=int, help="the HTTP status of the answer")
    p.add_argument("--body-file", type=Path, help="the page that came back")
    args = p.parse_args(argv)
    if args.status is None and args.body_file is None:
        print("Give --status, --body-file, or both.", file=sys.stderr)
        return 2
    try:
        page = first_part(args.body_file) if args.body_file else b""
    except OSError as err:
        print(f"Cannot read {args.body_file}: {err}", file=sys.stderr)
        return 2
    kind = name(args.status, page)
    if not kind:
        print("No mark of a refusal. That is no proof: read the page.")
        return 0
    print(f"{kind}: this answer looks like {KINDS[kind]}. It is no answer, and never a \"not found\".\n{next_step(kind)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
