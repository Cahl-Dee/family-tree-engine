#!/usr/bin/env python3
"""Ethical, zero-dependency CLI for Library of Congress archival research.
Adapted from starl3xx/ethical-genealogy-agent-kit (MIT License).

Routes automated research through official, sanctioned, low-friction Library of
Congress channels without ever bypassing Cloudflare, CAPTCHAs, or rate limits:

  1. sanborn          AWS Open Data S3 Sanborn Maps (50,600 maps, 440k JPEGs)
  2. labs             LC Labs Data Packages (books, phone/city directories,
                      stereographs, free-to-use photos)
  3. sru              Official LoC MARC21 Catalog SRU API (lx2.loc.gov)
  4. id-suggest       Official LoC Linked Data Service (id.loc.gov)
  5. iiif             Official LoC IIIF Image API (tile.loc.gov/image-services)
  6. dpla             Digital Public Library of America v2 (free API key)
  7. ia-loc           Internet Archive LoC mirror (collection:library_of_congress)
  8. american-stories Harvard AmericanStories Chronicling America corpus (HF)
  9. loc-api/chronam  Direct www.loc.gov JSON API (strictly gated on an
                      approved LOC_USER_AGENT, >=5s pacing, and 1h breaker)

Requires only Python 3.10+ standard library. Zero external packages.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

VERSION = "1.0.0"

DEFAULT_UA = (
    f"LoCArchiveEthicalCLI/{VERSION} "
    "(+https://github.com/starl3xx/ethical-genealogy-agent-kit; non-commercial research)"
)

SANBORN_S3_BASE = "https://loc-sanborn-maps.s3.us-west-2.amazonaws.com"
LOC_SRU_URL = "https://lx2.loc.gov/sru/lcdb"
LOC_ID_BASE = "https://id.loc.gov/authorities"
LOC_IIIF_BASE = "https://tile.loc.gov/image-services/iiif"
DPLA_API_BASE = "https://api.dp.la/v2/items"
IA_ADV_SEARCH = "https://archive.org/advancedsearch.php"
IA_FTS_SEARCH = "https://ia800100.us.archive.org/fulltext/inside.php"
HF_AMERICAN_STORIES_API = (
    "https://huggingface.co/api/datasets/dell-research-harvard/AmericanStories/tree/main"
)
HF_AMERICAN_STORIES_RESOLVE = (
    "https://huggingface.co/datasets/dell-research-harvard/AmericanStories/resolve/main"
)

LABS_PACKAGES: dict[str, dict[str, str]] = {
    "digitized-books": {
        "title": "Selected Digitized Books (90,414 books; 84,058 full texts)",
        "metadata_csv": "https://data.labs.loc.gov/digitized-books/metadata.csv",
        "portal": "https://data.labs.loc.gov/digitized-books/",
    },
    "telephone": {
        "title": "Digitized Telephone Directories, 1891-1988 (3,511 reels)",
        "metadata_csv": "https://data.labs.loc.gov/telephone/metadata.csv",
        "portal": "https://data.labs.loc.gov/telephone/",
    },
    "city-directories": {
        "title": "U.S. City Directory Holdings Inventory",
        "metadata_csv": "https://data.labs.loc.gov/directories/by-directory-type/City%20Directories/metadata.csv",
        "portal": "https://data.labs.loc.gov/directories/",
    },
    "stereographs": {
        "title": "Stereograph Card Images, 1850s-1924 (39,526 views)",
        "metadata_csv": "https://data.labs.loc.gov/stereographs/metadata.csv",
        "portal": "https://data.labs.loc.gov/stereographs/",
    },
    "free-to-use": {
        "title": "Free to Use and Reuse Sets (2,610 curated items)",
        "metadata_csv": "https://data.labs.loc.gov/free-to-use/metadata.csv",
        "portal": "https://data.labs.loc.gov/free-to-use/",
    },
}

MIN_HOST_GAP_SECONDS: dict[str, float] = {
    "www.loc.gov": 5.0,
    "loc.gov": 5.0,
    "tile.loc.gov": 2.0,
    "lx2.loc.gov": 1.5,
    "id.loc.gov": 1.0,
    "data.labs.loc.gov": 1.0,
    "api.dp.la": 1.0,
    "archive.org": 1.5,
    "huggingface.co": 1.0,
}

BREAKER_COOLDOWN_SECONDS = 3600  # 1 hour, matching LoC documented lockout window

# Allow large CSV fields in LC Labs metadata files
csv.field_size_limit(min(sys.maxsize, 10_000_000))


class EthicalAccessError(RuntimeError):
    """Raised when an ethical guardrail or Cloudflare circuit breaker blocks a request."""


class CircuitBreakerOpenError(EthicalAccessError):
    """Raised when a host has tripped a Cloudflare/WAF/429 circuit breaker."""


def find_git_common_root(start: Path) -> Path | None:
    """Resolve the primary repository root even when invoked from a Git worktree."""
    try:
        out = subprocess.check_output(
            ["git", "-C", str(start), "rev-parse", "--git-common-dir"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if not out:
            return None
        common = Path(out)
        if not common.is_absolute():
            common = (start / common).resolve()
        if common.name == ".git":
            return common.parent
        return common.parent
    except Exception:
        return None


def parse_dotenv_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE pairs from a .env file without executing shell code."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return values
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key or not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        values[key] = val
    return values


def load_config(env_file: str | None = None, cwd: Path | None = None) -> dict[str, str]:
    """Load LOC_USER_AGENT / DPLA_API_KEY / LOC_CACHE_DIR from env and .env files.

    Precedence: process environment > explicit --env-file > cwd/.env >
    parent/.env > git common root/.env.
    """
    base = (cwd or Path.cwd()).resolve()
    candidates: list[Path] = []
    if env_file:
        candidates.append(Path(env_file).expanduser().resolve())
    elif os.environ.get("LOC_ENV_FILE"):
        candidates.append(Path(os.environ["LOC_ENV_FILE"]).expanduser().resolve())

    cur = base
    for _ in range(6):
        candidates.append(cur / ".env")
        if cur.parent == cur:
            break
        cur = cur.parent

    git_root = find_git_common_root(base)
    if git_root:
        candidates.append(git_root / ".env")

    merged: dict[str, str] = {}
    seen: set[Path] = set()
    # Apply lower-precedence files first, higher-precedence last
    ordered = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            ordered.append(c)
    for path in reversed(ordered):
        merged.update(parse_dotenv_file(path))

    for key in (
        "LOC_USER_AGENT",
        "DPLA_API_KEY",
        "LOC_CACHE_DIR",
        "LOC_MIN_GAP_SECONDS",
        "HF_TOKEN",
    ):
        if os.environ.get(key):
            merged[key] = os.environ[key]

    return merged


def resolve_cache_dir(config: dict[str, str], cli_cache_dir: str | None = None) -> Path:
    if cli_cache_dir:
        d = Path(cli_cache_dir).expanduser().resolve()
    elif config.get("LOC_CACHE_DIR"):
        d = Path(config["LOC_CACHE_DIR"]).expanduser().resolve()
    else:
        git_root = find_git_common_root(Path.cwd())
        anchor = git_root if git_root else Path.cwd()
        d = anchor / ".cache" / "loc-archive"
    d.mkdir(parents=True, exist_ok=True)
    return d


def mask_secret(value: str | None) -> str:
    if not value:
        return "not set"
    if len(value) <= 6:
        return f"set ({len(value)} chars)"
    return f"set ({len(value)} chars, ****{value[-4:]})"


def mask_user_agent(value: str | None) -> str:
    if not value:
        return "not set"
    # LoC Computational Data Services issues per-user `<email> <token>` User-Agent
    # credentials, so redact the entire value like a secret in diagnostic output.
    return f"set ({len(value)} chars, redacted)"


class PoliteHttpClient:
    """Rate-limited stdlib HTTP client with a Cloudflare/429 circuit breaker."""

    def __init__(
        self,
        cache_dir: Path,
        default_ua: str = DEFAULT_UA,
        loc_user_agent: str | None = None,
        min_gap_override: float | None = None,
        sleep_fn=time.sleep,
        now_fn=time.time,
        opener=urllib.request.urlopen,
    ) -> None:
        self.cache_dir = cache_dir
        self.state_path = cache_dir / "rate_state.json"
        self.default_ua = default_ua
        self.loc_user_agent = loc_user_agent
        self.min_gap_override = min_gap_override
        self._sleep = sleep_fn
        self._now = now_fn
        self._opener = opener

    def _load_state(self) -> dict[str, Any]:
        if not self.state_path.is_file():
            return {"hosts": {}}
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("hosts"), dict):
                return data
        except Exception:
            pass
        return {"hosts": {}}

    def _save_state(self, state: dict[str, Any]) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(self.state_path)

    def host_status(self) -> dict[str, Any]:
        state = self._load_state()
        now = self._now()
        out: dict[str, Any] = {}
        for host, info in sorted(state.get("hosts", {}).items()):
            until = float(info.get("breaker_until", 0) or 0)
            out[host] = {
                "status": "BREAKER_OPEN" if until > now else "open",
                "cooldown_remaining_s": max(0, int(until - now)),
                "reason": info.get("breaker_reason") if until > now else None,
                "last_request_ts": info.get("last_ts"),
            }
        return out

    def clear_breaker(self, host: str) -> None:
        state = self._load_state()
        if host in state.get("hosts", {}):
            state["hosts"][host]["breaker_until"] = 0
            state["hosts"][host]["breaker_reason"] = None
            self._save_state(state)

    def _trip_breaker(self, host: str, reason: str, cooldown_s: int = BREAKER_COOLDOWN_SECONDS) -> None:
        state = self._load_state()
        hosts = state.setdefault("hosts", {})
        entry = hosts.setdefault(host, {})
        entry["breaker_until"] = self._now() + cooldown_s
        entry["breaker_reason"] = reason
        entry["last_ts"] = self._now()
        self._save_state(state)

    def _check_and_pace(self, host: str) -> None:
        state = self._load_state()
        hosts = state.setdefault("hosts", {})
        entry = hosts.setdefault(host, {})
        now = self._now()
        until = float(entry.get("breaker_until", 0) or 0)
        if until > now:
            rem = int(until - now)
            reason = entry.get("breaker_reason") or "Cloudflare/rate-limit challenge"
            raise CircuitBreakerOpenError(
                f"Circuit breaker OPEN for {host} ({rem}s remaining): {reason}. "
                "Do not attempt to bypass Cloudflare/WAF challenges. "
                "Use official open endpoints (sanborn, labs, sru, iiif, dpla, ia-loc) "
                "or wait until cooldown expires."
            )

        gap = self.min_gap_override
        if gap is None:
            gap = MIN_HOST_GAP_SECONDS.get(host, 1.0)
        last_ts = float(entry.get("last_ts", 0) or 0)
        wait_s = (last_ts + gap) - now
        if wait_s > 0:
            self._sleep(wait_s)
        entry["last_ts"] = self._now()
        self._save_state(state)

    @staticmethod
    def is_cloudflare_challenge(status: int, headers: dict[str, str], body_snippet: bytes) -> bool:
        h_lower = {k.lower(): v for k, v in headers.items()}
        if h_lower.get("cf-mitigated", "").lower() == "challenge":
            return True
        if status in (403, 503):
            text = body_snippet[:2048].decode("utf-8", errors="ignore").lower()
            markers = (
                "<title>just a moment...</title>",
                "cf-turnstile",
                "challenge-platform",
                "enable javascript and cookies to continue",
                "checking your browser",
            )
            if any(m in text for m in markers):
                return True
        return False

    def fetch(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        timeout: int = 30,
        use_loc_ua: bool = False,
        max_bytes: int | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        parsed = urllib.parse.urlparse(url)
        host = (parsed.hostname or "").lower()
        if not host:
            raise ValueError(f"Invalid URL: {url}")

        if host in ("www.loc.gov", "loc.gov"):
            if not self.loc_user_agent:
                raise EthicalAccessError(
                    "Direct www.loc.gov requests are disabled until LOC_USER_AGENT is set "
                    "in your environment or .env file after receiving a Library of Congress "
                    "User-Agent allowlist exception. A person asks for it with one email to "
                    "compdataservices@ask.loc.gov (the web form https://ask.loc.gov/dataservices "
                    "was closed on 2026-12-28). "
                    "In the meantime, use open zero-Cloudflare subcommands: "
                    "sanborn, labs, sru, id-suggest, iiif, dpla, ia-loc, american-stories."
                )
            use_loc_ua = True

        self._check_and_pace(host)

        req_headers = {"User-Agent": self.loc_user_agent if (use_loc_ua and self.loc_user_agent) else self.default_ua}
        if headers:
            req_headers.update(headers)

        req = urllib.request.Request(url, headers=req_headers)
        for attempt in range(2):
            try:
                with self._opener(req, timeout=timeout) as resp:
                    status = getattr(resp, "status", 200)
                    resp_headers = dict(resp.headers.items())
                    body = resp.read(max_bytes) if max_bytes is not None else resp.read()
                    if self.is_cloudflare_challenge(status, resp_headers, body):
                        self._trip_breaker(host, f"Cloudflare challenge (HTTP {status})")
                        raise CircuitBreakerOpenError(
                            f"Cloudflare challenge encountered on {host} (HTTP {status}). "
                            "Tripped 1-hour circuit breaker; stopping cleanly."
                        )
                    return status, resp_headers, body
            except urllib.error.HTTPError as e:
                try:
                    resp_headers = dict(e.headers.items()) if e.headers else {}
                    snippet = e.read(4096) if hasattr(e, "read") else b""
                finally:
                    e.close()
                if e.code == 429:
                    retry_after = int(resp_headers.get("Retry-After", BREAKER_COOLDOWN_SECONDS) or BREAKER_COOLDOWN_SECONDS)
                    self._trip_breaker(host, f"HTTP 429 Too Many Requests", max(retry_after, 300))
                    raise CircuitBreakerOpenError(
                        f"HTTP 429 rate-limit received from {host}. Tripped circuit breaker; stopping cleanly."
                    ) from e
                if self.is_cloudflare_challenge(e.code, resp_headers, snippet):
                    self._trip_breaker(host, f"Cloudflare challenge (HTTP {e.code})")
                    raise CircuitBreakerOpenError(
                        f"Cloudflare challenge encountered on {host} (HTTP {e.code}). "
                        "Tripped 1-hour circuit breaker; stopping cleanly. "
                        "If you have not requested a User-Agent exception yet, a person can send one "
                        "email to compdataservices@ask.loc.gov. Do not retry to see if it changed."
                    ) from e
                if e.code == 503 and attempt == 0:
                    delay = 6.0
                    try:
                        ra = resp_headers.get("Retry-After")
                        if ra and str(ra).strip().isdigit():
                            delay = min(max(float(ra), 2.0), 30.0)
                    except ValueError:
                        pass
                    self._sleep(delay)
                    continue
                raise
        raise RuntimeError(f"Unexpected retry loop exit for {url}")

    def download_file(
        self,
        url: str,
        dest: Path,
        *,
        headers: dict[str, str] | None = None,
        timeout: int = 60,
        verify_image: bool = False,
        use_loc_ua: bool = False,
    ) -> dict[str, Any]:
        parsed = urllib.parse.urlparse(url)
        host = (parsed.hostname or "").lower()
        if host in ("www.loc.gov", "loc.gov") and not self.loc_user_agent:
            raise EthicalAccessError("Direct www.loc.gov downloads require LOC_USER_AGENT.")
        self._check_and_pace(host)

        req_headers = {"User-Agent": self.loc_user_agent if (use_loc_ua and self.loc_user_agent) else self.default_ua}
        if headers:
            req_headers.update(headers)

        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(url, headers=req_headers)
        first_chunk = b""
        total = 0
        try:
            with self._opener(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                resp_headers = dict(resp.headers.items())
                with open(tmp, "wb") as out_f:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        if not first_chunk:
                            first_chunk = chunk[:4096]
                            if self.is_cloudflare_challenge(status, resp_headers, first_chunk):
                                tmp.unlink(missing_ok=True)
                                self._trip_breaker(host, f"Cloudflare challenge (HTTP {status})")
                                raise CircuitBreakerOpenError(
                                    f"Cloudflare challenge encountered on {host} while downloading."
                                )
                        out_f.write(chunk)
                        total += len(chunk)
        except urllib.error.HTTPError as e:
            tmp.unlink(missing_ok=True)
            try:
                resp_headers = dict(e.headers.items()) if e.headers else {}
                snippet = e.read(4096) if hasattr(e, "read") else b""
            finally:
                e.close()
            if e.code == 429 or self.is_cloudflare_challenge(e.code, resp_headers, snippet):
                self._trip_breaker(host, f"HTTP {e.code} challenge/rate-limit")
                raise CircuitBreakerOpenError(
                    f"Challenge or rate limit (HTTP {e.code}) on {host}; tripped circuit breaker."
                ) from e
            raise
        except Exception:
            tmp.unlink(missing_ok=True)
            raise

        if verify_image and not is_valid_image_magic(first_chunk):
            tmp.unlink(missing_ok=True)
            raise RuntimeError(
                f"Downloaded payload from {url} failed image magic-byte check "
                f"(first bytes: {first_chunk[:16]!r}); refused to save corrupt/HTML file."
            )

        tmp.replace(dest)
        return {"path": str(dest), "bytes": total, "url": url}


def is_valid_image_magic(data: bytes) -> bool:
    return (
        data.startswith(b"\xff\xd8\xff")  # JPEG
        or data.startswith(b"\x89PNG\r\n\x1a\n")  # PNG
        or data.startswith((b"GIF87a", b"GIF89a"))  # GIF
        or (data.startswith(b"RIFF") and data[8:12] == b"WEBP")  # WebP
        or data.startswith((b"II*\x00", b"MM\x00*"))  # TIFF
    )


def extract_year(text: str | None) -> int | None:
    if not text:
        return None
    m = re.search(r"\b(1[5-9]\d{2}|20\d{2})\b", str(text))
    return int(m.group(1)) if m else None


def year_in_range(date_text: str | None, y_from: int | None, y_to: int | None) -> bool:
    if y_from is None and y_to is None:
        return True
    y = extract_year(date_text)
    if y is None:
        return False
    if y_from is not None and y < y_from:
        return False
    if y_to is not None and y > y_to:
        return False
    return True


def ensure_cached_csv(
    client: PoliteHttpClient, url: str, cache_name: str, refresh: bool = False
) -> Path:
    dest = client.cache_dir / cache_name
    if dest.is_file() and dest.stat().st_size > 0 and not refresh:
        return dest
    client.download_file(url, dest, timeout=180)
    return dest


# ---------------------------------------------------------------------------
# 1. Sanborn Maps AWS Open Data S3 (zero Cloudflare)
# ---------------------------------------------------------------------------
def extract_sanborn_id(item_url: str) -> str:
    m = re.search(r"(sanborn[0-9A-Za-z_]+)", item_url or "")
    return m.group(1) if m else ""


def list_sanborn_s3_sheets(client: PoliteHttpClient, state: str, sanborn_id: str) -> list[dict[str, Any]]:
    prefix = f"maps-by-state/{state}/data/{sanborn_id}_"
    qs = urllib.parse.urlencode({"list-type": "2", "prefix": prefix, "max-keys": "1000"})
    url = f"{SANBORN_S3_BASE}/?{qs}"
    _, _, body = client.fetch(url, timeout=20)
    root = ET.fromstring(body)
    ns = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
    sheets: list[dict[str, Any]] = []
    for c in root.findall("s3:Contents", ns):
        key = c.findtext("s3:Key", "", ns)
        size = int(c.findtext("s3:Size", "0", ns) or 0)
        if not key.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        encoded_key = urllib.parse.quote(key, safe="/")
        sheets.append(
            {
                "key": key,
                "filename": Path(key).name,
                "bytes": size,
                "url": f"{SANBORN_S3_BASE}/{encoded_key}",
            }
        )
    # Sort naturally by trailing sheet number (_1.jpg, _2.jpg, ..., _10.jpg)
    def sort_key(item: dict[str, Any]) -> tuple[int, str]:
        m = re.search(r"_(\d+)\.[a-z]+$", item["filename"].lower())
        return (int(m.group(1)) if m else 999999, item["filename"])

    sheets.sort(key=sort_key)
    return sheets


def cmd_sanborn(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    if args.list_sheets:
        if not args.state:
            raise ValueError("--list-sheets requires --state (e.g., --state Iowa)")
        sheets = list_sanborn_s3_sheets(client, args.state, args.list_sheets)
        downloaded: list[dict[str, Any]] = []
        if args.download_dir:
            out_dir = Path(args.download_dir).expanduser().resolve()
            targets = sheets[: args.max_sheets] if args.max_sheets else sheets
            for sh in targets:
                res = client.download_file(
                    sh["url"], out_dir / sh["filename"], verify_image=True, timeout=60
                )
                downloaded.append(res)
        return {
            "source": "LoC Sanborn Maps AWS Open Data S3 (s3://loc-sanborn-maps)",
            "sanborn_id": args.list_sheets,
            "state": args.state,
            "sheet_count": len(sheets),
            "sheets": sheets,
            "downloaded": downloaded,
        }

    csv_path = ensure_cached_csv(
        client,
        f"{SANBORN_S3_BASE}/metadata.csv",
        "sanborn_metadata.csv",
        refresh=args.refresh_cache,
    )
    state_q = (args.state or "").strip().lower()
    city_q = (args.city or "").strip().lower()
    county_q = (args.county or "").strip().lower()
    text_q = (args.query or "").strip().lower()

    matches: list[dict[str, Any]] = []
    total_scanned = 0
    with open(csv_path, "r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_scanned += 1
            st_val = (row.get("State_text") or row.get("State_Region") or "").strip()
            ct_val = (row.get("City_text") or "").strip()
            co_val = (row.get("County_text") or row.get("County") or "").strip()
            title = (row.get("Title") or "").strip()
            dt = (row.get("Date") or "").strip()
            if state_q and state_q not in st_val.lower():
                continue
            if city_q and city_q not in ct_val.lower() and city_q not in title.lower():
                continue
            if county_q and county_q not in co_val.lower() and county_q not in title.lower():
                continue
            if not year_in_range(dt, args.year_from, args.year_to):
                continue
            if text_q:
                blob = " ".join(
                    [title, st_val, ct_val, co_val, row.get("Notes") or "", row.get("Location_text") or ""]
                ).lower()
                if text_q not in blob:
                    continue
            sid = extract_sanborn_id(row.get("Id") or "")
            matches.append(
                {
                    "sanborn_id": sid,
                    "title": title,
                    "date": dt,
                    "city": ct_val,
                    "county": co_val,
                    "state": st_val,
                    "sheets": int(float(row["Number_of_files"])) if row.get("Number_of_files") else None,
                    "coordinates": row.get("Coordinates") or None,
                    "loc_url": (row.get("Id") or "").replace("http://", "https://"),
                    "s3_prefix": f"{SANBORN_S3_BASE}/maps-by-state/{st_val}/data/{sid}_" if (sid and st_val) else None,
                    "notes": row.get("Notes") or "",
                }
            )

    matches.sort(key=lambda r: (r["date"] or "9999", r["city"], r["sanborn_id"]))
    return {
        "source": "LoC Sanborn Maps AWS Open Data S3 (s3://loc-sanborn-maps)",
        "cache_path": str(csv_path),
        "total_scanned": total_scanned,
        "total_matches": len(matches),
        "results": matches[: args.limit],
    }


# ---------------------------------------------------------------------------
# 2. LC Labs Open Data Packages (zero Cloudflare)
# ---------------------------------------------------------------------------
def cmd_labs(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    if args.package == "list":
        return {
            "source": "LC Labs Exploratory Data Packages (https://data.labs.loc.gov/packages/)",
            "packages": LABS_PACKAGES,
        }
    pkg = LABS_PACKAGES[args.package]
    csv_path = ensure_cached_csv(
        client,
        pkg["metadata_csv"],
        f"labs_{args.package}_metadata.csv",
        refresh=args.refresh_cache,
    )
    tokens = [t.lower() for t in (args.query or "").split() if t.strip()]
    state_q = (args.state or "").strip().lower()
    city_q = (args.city or "").strip().lower()

    results: list[dict[str, Any]] = []
    total_scanned = 0
    total_matches = 0
    with open(csv_path, "r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_scanned += 1
            title = (row.get("Title") or row.get("title") or "").strip()
            dt = (row.get("Date") or row.get("date") or row.get("Date_text") or "").strip()
            loc_str = " | ".join(
                filter(
                    None,
                    [
                        row.get("Location_text"),
                        row.get("Location_full_name"),
                        row.get("location"),
                        row.get("location_city"),
                        row.get("location_state"),
                        row.get("State_Region"),
                        row.get("State_region"),
                        row.get("Locality"),
                        row.get("Location_State"),
                    ],
                )
            )
            if state_q and state_q not in loc_str.lower() and state_q not in title.lower():
                continue
            if city_q and city_q not in loc_str.lower() and city_q not in title.lower():
                continue
            if not year_in_range(dt, args.year_from, args.year_to):
                continue
            if tokens:
                haystack = " ".join(
                    str(v)
                    for k, v in row.items()
                    if v and k.lower() in (
                        "title", "other_title", "description", "notes", "subject",
                        "subjects", "subject_headings", "contributor", "contributors",
                        "creators_names", "location", "location_text", "location_full_name",
                        "locality", "state_region", "genre", "set", "source_collection",
                    )
                ).lower()
                if not all(tok in haystack for tok in tokens):
                    continue
            total_matches += 1
            if len(results) < args.limit:
                url = (row.get("Url") or row.get("url") or row.get("Id") or row.get("id") or "").replace(
                    "http://", "https://"
                )
                results.append(
                    {
                        "title": title,
                        "date": dt,
                        "location": loc_str[:200],
                        "url": url,
                        "preview_url": row.get("Preview_url") or row.get("image_url") or None,
                        "iiif_manifest": row.get("IIIF_manifest") or None,
                        "lccn": row.get("Lccn") or row.get("number_lccn") or row.get("Object_id") or None,
                        "contributor": (row.get("contributor") or row.get("Creators_names") or row.get("Contributors") or "")[:160],
                        "notes": (row.get("Notes") or row.get("description") or "")[:240],
                    }
                )

    return {
        "source": f"LC Labs Data Package: {args.package}",
        "description": pkg["title"],
        "portal": pkg["portal"],
        "cache_path": str(csv_path),
        "total_scanned": total_scanned,
        "total_matches": total_matches,
        "results": results,
    }


# ---------------------------------------------------------------------------
# 3. Official LoC SRU MARC21 Catalog API (lx2.loc.gov, zero Cloudflare)
# ---------------------------------------------------------------------------
def parse_sru_marcxml(xml_bytes: bytes) -> dict[str, Any]:
    root = ET.fromstring(xml_bytes)
    ns = {
        "zs": "http://www.loc.gov/zing/srw/",
        "marc": "http://www.loc.gov/MARC21/slim",
    }
    total = int(root.findtext("zs:numberOfRecords", "0", ns) or 0)
    records: list[dict[str, Any]] = []
    for rec in root.findall(".//marc:record", ns):
        ctrl_id = ""
        for cf in rec.findall("marc:controlfield", ns):
            if cf.attrib.get("tag") == "001":
                ctrl_id = (cf.text or "").strip()

        def subfields(tag: str, codes: str | None = None) -> list[str]:
            vals = []
            for df in rec.findall("marc:datafield", ns):
                if df.attrib.get("tag") != tag:
                    continue
                parts = []
                for sf in df.findall("marc:subfield", ns):
                    if codes is None or sf.attrib.get("code") in codes:
                        if sf.text:
                            parts.append(sf.text.strip())
                if parts:
                    vals.append(" ".join(parts))
            return vals

        lccn_list = subfields("010", "a")
        lccn = re.sub(r"\s+", "", lccn_list[0]) if lccn_list else ""
        title_parts = subfields("245", "abc")
        authors = subfields("100", "ad") + subfields("110", "ab") + subfields("700", "ad")
        imprints = subfields("260", "abc") + subfields("264", "abc")
        subjects = subfields("650", "axvyz") + subfields("651", "axvyz")
        call_numbers = subfields("050", "ab")
        urls = subfields("856", "u")
        notes = subfields("500", "a") + subfields("520", "a")

        records.append(
            {
                "control_id": ctrl_id,
                "lccn": lccn or None,
                "lccn_url": f"https://lccn.loc.gov/{lccn}" if lccn else None,
                "title": title_parts[0] if title_parts else "",
                "authors": authors[:4],
                "imprint": imprints[0] if imprints else "",
                "call_number": call_numbers[0] if call_numbers else None,
                "subjects": subjects[:8],
                "electronic_urls": urls[:6],
                "notes": notes[:3],
            }
        )
    return {"total_records": total, "returned": len(records), "records": records}


def build_cql_query(
    query: str | None = None,
    title: str | None = None,
    author: str | None = None,
    subject: str | None = None,
    place: str | None = None,
) -> str:
    clauses: list[str] = []
    if query:
        # Pass raw CQL through if it already uses an index prefix (e.g., dc.title=...)
        if re.search(r"\b(?:dc|bath|bib|rec)\.[a-zA-Z]+\s*=", query):
            clauses.append(f"({query})")
        else:
            escaped = query.replace('"', "")
            clauses.append(f'dc.anywhere="{escaped}"')
    if title:
        clauses.append(f'dc.title="{title.replace(chr(34), "")}"')
    if author:
        clauses.append(f'dc.creator="{author.replace(chr(34), "")}"')
    if subject:
        clauses.append(f'dc.subject="{subject.replace(chr(34), "")}"')
    if place:
        clauses.append(f'dc.subject="{place.replace(chr(34), "")}"')
    if not clauses:
        raise ValueError("Provide at least one of --query, --title, --author, --subject, or --place")
    return " and ".join(clauses)


def cmd_sru(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    cql = build_cql_query(args.query, args.title, args.author, args.subject, args.place)
    params = {
        "version": "1.1",
        "operation": "searchRetrieve",
        "query": cql,
        "startRecord": str(args.start),
        "maximumRecords": str(args.limit),
    }
    url = f"{LOC_SRU_URL}?{urllib.parse.urlencode(params)}"
    _, _, body = client.fetch(url, timeout=25)
    parsed = parse_sru_marcxml(body)
    return {"source": "Library of Congress SRU Catalog (lx2.loc.gov/sru/lcdb)", "cql": cql, **parsed}


# ---------------------------------------------------------------------------
# 4. Official LoC Linked Data Service (id.loc.gov, zero Cloudflare)
# ---------------------------------------------------------------------------
def cmd_id_suggest(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    scheme = args.scheme
    qs = urllib.parse.urlencode({"q": args.query, "count": str(args.limit)})
    url = f"{LOC_ID_BASE}/{scheme}/suggest2/?{qs}"
    _, _, body = client.fetch(url, timeout=15)
    data = json.loads(body.decode("utf-8"))
    return {
        "source": f"LoC Linked Data Service (id.loc.gov/authorities/{scheme})",
        "query": args.query,
        "count": data.get("count", 0),
        "hits": [
            {
                "label": h.get("aLabel") or h.get("suggestLabel"),
                "uri": h.get("uri"),
                "token": h.get("token"),
            }
            for h in data.get("hits", [])
        ],
    }


# ---------------------------------------------------------------------------
# 5. Official LoC IIIF Image Service (tile.loc.gov/image-services/iiif)
# ---------------------------------------------------------------------------
def normalize_iiif_base(service_or_url: str) -> str:
    s = service_or_url.strip().rstrip("/")
    if s.endswith("/info.json"):
        s = s[: -len("/info.json")]
    # Strip trailing IIIF image parameters (/full/.../0/default.jpg) if user pasted a full image URL
    m = re.match(r"^(https?://tile\.loc\.gov/image-services/iiif/[^/]+)", s)
    if m:
        return m.group(1).replace("http://", "https://")
    if s.startswith("http://") or s.startswith("https://"):
        return s.replace("http://", "https://")
    return f"{LOC_IIIF_BASE}/{s}"


def cmd_iiif(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    base = normalize_iiif_base(args.service)
    info_url = f"{base}/info.json"
    _, _, body = client.fetch(info_url, timeout=20)
    info = json.loads(body.decode("utf-8"))
    image_url = f"{base}/{args.region}/{args.size}/{args.rotation}/default.{args.format}"
    out: dict[str, Any] = {
        "source": "LoC IIIF Image Service (tile.loc.gov/image-services/iiif)",
        "base_url": base,
        "width": info.get("width"),
        "height": info.get("height"),
        "image_url": image_url,
    }
    if args.download:
        dest = Path(args.download).expanduser().resolve()
        out["downloaded"] = client.download_file(image_url, dest, verify_image=True, timeout=60)
    return out


# ---------------------------------------------------------------------------
# 6. Digital Public Library of America (api.dp.la, free API key, zero CF)
# ---------------------------------------------------------------------------
def cmd_dpla(args: argparse.Namespace, client: PoliteHttpClient, config: dict[str, str]) -> dict[str, Any]:
    api_key = config.get("DPLA_API_KEY")
    if not api_key:
        raise EthicalAccessError(
            "DPLA_API_KEY is not set. Request a free key via "
            "`curl -X POST https://api.dp.la/v2/api_key/YOUR_EMAIL` and add "
            "DPLA_API_KEY=<key> to your git-ignored .env file."
        )
    params: dict[str, str] = {
        "page_size": str(args.limit),
        "page": str(args.page),
    }
    if args.query:
        params["q"] = args.query
    if args.provider:
        params["provider.name"] = args.provider
    if args.state:
        params["sourceResource.spatial.state"] = args.state
    if args.type:
        params["sourceResource.type"] = args.type
    if args.year_from:
        params["sourceResource.date.after"] = f"{args.year_from}-01-01"
    if args.year_to:
        params["sourceResource.date.before"] = f"{args.year_to}-12-31"

    url = f"{DPLA_API_BASE}?{urllib.parse.urlencode(params)}"
    _, _, body = client.fetch(url, headers={"Authorization": api_key}, timeout=20)
    data = json.loads(body.decode("utf-8"))
    items = []
    for doc in data.get("docs", []):
        sr = doc.get("sourceResource") or {}
        title = sr.get("title")
        if isinstance(title, list):
            title = title[0] if title else ""
        dt = sr.get("date")
        if isinstance(dt, list):
            dt = dt[0].get("displayDate") if (dt and isinstance(dt[0], dict)) else (dt[0] if dt else "")
        elif isinstance(dt, dict):
            dt = dt.get("displayDate", "")
        prov = doc.get("provider")
        prov_name = prov.get("name") if isinstance(prov, dict) else prov
        dprov = doc.get("dataProvider")
        dprov_name = dprov.get("name") if isinstance(dprov, dict) else dprov
        items.append(
            {
                "id": doc.get("id"),
                "title": title,
                "date": dt,
                "creator": sr.get("creator"),
                "provider": prov_name,
                "data_provider": dprov_name,
                "is_shown_at": doc.get("isShownAt"),
                "preview": doc.get("object"),
                "rights": sr.get("rights"),
            }
        )
    return {
        "source": "Digital Public Library of America API v2 (api.dp.la)",
        "total_count": data.get("count", 0),
        "page": args.page,
        "results": items,
    }


# ---------------------------------------------------------------------------
# 7. Internet Archive Library of Congress Mirror (zero Cloudflare)
# ---------------------------------------------------------------------------
def cmd_ia_loc(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    if args.fulltext_item:
        if not args.query:
            raise ValueError("--fulltext-item requires --query")
        qs = urllib.parse.urlencode({"item_id": args.fulltext_item, "q": args.query})
        url = f"{IA_FTS_SEARCH}?{qs}"
        _, _, body = client.fetch(url, timeout=25)
        raw = body.decode("utf-8", errors="replace").strip()
        # Handle optional JSONP wrapper
        if raw.startswith("reply(") and raw.endswith(")"):
            raw = raw[6:-1]
        data = json.loads(raw)
        matches = []
        for m in data.get("matches", [])[: args.limit]:
            par = m.get("par", [{}])
            page_num = par[0].get("page") if par else None
            matches.append(
                {
                    "page": page_num,
                    "text": re.sub(r"<[^>]+>", "", m.get("text", "")).strip(),
                    "viewer_url": (
                        f"https://archive.org/details/{args.fulltext_item}/page/n{page_num}/mode/2up"
                        if page_num is not None
                        else f"https://archive.org/details/{args.fulltext_item}"
                    ),
                }
            )
        return {
            "source": "Internet Archive Full-Text Inside-Book Search",
            "identifier": args.fulltext_item,
            "query": args.query,
            "total_matches": len(data.get("matches", [])),
            "matches": matches,
        }

    parts = ["collection:library_of_congress"]
    if args.query:
        parts.append(f"({args.query})")
    if args.mediatype:
        parts.append(f"mediatype:{args.mediatype}")
    if args.year_from or args.year_to:
        yf = args.year_from or 1600
        yt = args.year_to or 2030
        parts.append(f"year:[{yf} TO {yt}]")
    q_expr = " AND ".join(parts)

    params = [
        ("q", q_expr),
        ("fl[]", "identifier"),
        ("fl[]", "title"),
        ("fl[]", "creator"),
        ("fl[]", "year"),
        ("fl[]", "mediatype"),
        ("fl[]", "subject"),
        ("rows", str(args.limit)),
        ("page", str(args.page)),
        ("output", "json"),
    ]
    url = f"{IA_ADV_SEARCH}?{urllib.parse.urlencode(params)}"
    _, _, body = client.fetch(url, timeout=25)
    resp = json.loads(body.decode("utf-8")).get("response", {})
    docs = []
    for d in resp.get("docs", []):
        ident = d.get("identifier", "")
        docs.append(
            {
                "identifier": ident,
                "title": d.get("title"),
                "creator": d.get("creator"),
                "year": d.get("year"),
                "mediatype": d.get("mediatype"),
                "url": f"https://archive.org/details/{ident}" if ident else None,
            }
        )
    return {
        "source": "Internet Archive collection:library_of_congress",
        "query": q_expr,
        "total_found": resp.get("numFound", 0),
        "results": docs,
    }


# ---------------------------------------------------------------------------
# 8. Harvard AmericanStories on Hugging Face (Chronicling America 1770-1964)
# ---------------------------------------------------------------------------
def american_stories_page_meta(page: dict[str, Any], member_name: str) -> dict[str, Any]:
    """Page metadata from an AmericanStories scan file.

    `lccn` is an object (title, lccn, state), the date sits under `edition`,
    and `page_number` is often "na" (the filename then carries `_p<N>_`).
    """
    info = page.get("lccn")
    if not isinstance(info, dict):
        info = {"lccn": info}
    edition = page.get("edition")
    if not isinstance(edition, dict):
        edition = {"edition": edition}
    page_no = page.get("page_number")
    if page_no in (None, "", "na"):
        m = re.search(r"_p(\d+)_", member_name)
        page_no = int(m.group(1)) if m else None
    return {
        "date": edition.get("date") or page.get("date"),
        "newspaper": str(page.get("newspaper_name") or info.get("title") or info.get("lccn") or ""),
        "lccn": info.get("lccn"),
        "page": page_no,
        "edition": edition.get("edition"),
    }


def cmd_american_stories(
    args: argparse.Namespace, client: PoliteHttpClient, config: dict[str, str]
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {config['HF_TOKEN']}"} if config.get("HF_TOKEN") else None
    if args.list_years or not args.year:
        _, _, body = client.fetch(HF_AMERICAN_STORIES_API, headers=headers, timeout=25)
        items = json.loads(body.decode("utf-8"))
        years = []
        for x in items:
            m = re.match(r"^faro_(\d{4})\.tar\.gz$", x.get("path", ""))
            if m:
                yr = int(m.group(1))
                if args.year_from and yr < args.year_from:
                    continue
                if args.year_to and yr > args.year_to:
                    continue
                years.append(
                    {
                        "year": yr,
                        "file": x["path"],
                        "size_mib": round(x.get("size", 0) / (1024 * 1024), 1),
                        "url": f"{HF_AMERICAN_STORIES_RESOLVE}/{x['path']}",
                    }
                )
        years.sort(key=lambda r: r["year"])
        return {
            "source": "Harvard AmericanStories (Hugging Face, CC-BY-4.0, Chronicling America OCR)",
            "count": len(years),
            "years": years,
        }

    fname = f"faro_{args.year}.tar.gz"
    tar_dir = client.cache_dir / "american_stories"
    tar_path = tar_dir / fname
    if not tar_path.is_file():
        if not args.download_year:
            raise ValueError(
                f"{fname} is not cached yet at {tar_path}. "
                "Re-run with --download-year to download this single year tarball "
                "(check size first with `american-stories --list-years`)."
            )
        client.download_file(
            f"{HF_AMERICAN_STORIES_RESOLVE}/{fname}", tar_path, headers=headers, timeout=600
        )

    if not args.query:
        return {
            "source": "Harvard AmericanStories",
            "year": args.year,
            "cached_tarball": str(tar_path),
            "size_mib": round(tar_path.stat().st_size / (1024 * 1024), 1),
        }

    tokens = [t.lower() for t in args.query.split() if t.strip()]
    paper_q = (args.newspaper or "").strip().lower()
    hits: list[dict[str, Any]] = []
    pages_scanned = 0

    with tarfile.open(tar_path, "r:gz") as tf:
        for member in tf:
            if not member.isfile() or not member.name.endswith(".json"):
                continue
            pages_scanned += 1
            fobj = tf.extractfile(member)
            if not fobj:
                continue
            try:
                page = json.loads(fobj.read().decode("utf-8", errors="replace"))
            except Exception:
                continue
            meta = american_stories_page_meta(page, member.name)
            if paper_q and paper_q not in f'{meta["newspaper"]} {meta["lccn"]}'.lower():
                continue
            # The dataset's key is "full articles" (with a space).
            for art in page.get("full articles", []) or []:
                headline = str(art.get("headline") or "")
                body_txt = str(art.get("article") or "")
                combined = (headline + " " + body_txt).lower()
                if all(tok in combined for tok in tokens):
                    hits.append(
                        {
                            **meta,
                            "headline": headline[:180],
                            "snippet": body_txt[:400],
                            "article_id": art.get("article_id"),
                        }
                    )
                    if len(hits) >= args.limit:
                        break
            if len(hits) >= args.limit:
                break

    return {
        "source": "Harvard AmericanStories (local cached tarball search)",
        "year": args.year,
        "query": args.query,
        "pages_scanned": pages_scanned,
        "returned": len(hits),
        "hits": hits,
    }


# ---------------------------------------------------------------------------
# 9. Direct www.loc.gov JSON API & Chronicling America (gated on LOC_USER_AGENT)
# ---------------------------------------------------------------------------
def cmd_loc_api(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    if args.item_id:
        clean_id = args.item_id.strip().strip("/")
        url = f"https://www.loc.gov/item/{urllib.parse.quote(clean_id, safe='/')}/?fo=json"
    else:
        params: dict[str, Any] = {"fo": "json", "c": str(args.limit), "sp": str(args.page)}
        if args.query:
            params["q"] = args.query
        if args.dates:
            params["dates"] = args.dates
        if args.fa:
            params["fa"] = args.fa
        if args.collection:
            slug = args.collection.strip().strip("/")
            base = f"https://www.loc.gov/collections/{slug}/"
        else:
            base = "https://www.loc.gov/search/"
        url = f"{base}?{urllib.parse.urlencode(params, doseq=True, safe=':/')}"

    _, _, body = client.fetch(
        url,
        headers={"Accept": "application/json"},
        use_loc_ua=True,
        timeout=45,
    )
    data = json.loads(body.decode("utf-8"))
    if args.item_id:
        item = data.get("item", {})
        return {
            "source": "www.loc.gov Item JSON API",
            "url": url,
            "id": item.get("id"),
            "title": item.get("title"),
            "date": item.get("date"),
            "contributors": item.get("contributor_names"),
            "subjects": item.get("subject"),
            "resources": data.get("resources", [])[:5],
        }
    results = []
    for r in data.get("results", []):
        results.append(
            {
                "id": r.get("id"),
                "title": r.get("title"),
                "date": r.get("date"),
                "location": r.get("location"),
                "partof": r.get("partof"),
                "url": r.get("url"),
                "image_url": r.get("image_url", [None])[0] if isinstance(r.get("image_url"), list) else r.get("image_url"),
            }
        )
    pag = data.get("pagination", {})
    return {
        "source": "www.loc.gov JSON API",
        "url": url,
        "total": pag.get("of"),
        "page": pag.get("current"),
        "results": results,
    }


def cmd_chronam(args: argparse.Namespace, client: PoliteHttpClient) -> dict[str, Any]:
    fa: list[str] = []
    if args.state:
        fa.append(f"location_state:{args.state.lower()}")
    if args.lccn:
        fa.append(f"number_lccn:{args.lccn}")
    dates = None
    if args.date_from or args.date_to:
        dates = f"{args.date_from or '1756'}/{args.date_to or '1963'}"

    ns = argparse.Namespace(
        item_id=None,
        collection="chronicling-america",
        query=args.query,
        dates=dates,
        fa=fa or None,
        limit=args.limit,
        page=args.page,
    )
    res = cmd_loc_api(ns, client)
    res["source"] = "Chronicling America via www.loc.gov JSON API"
    return res


# ---------------------------------------------------------------------------
# 10. Doctor & diagnostics
# ---------------------------------------------------------------------------
def cmd_doctor(args: argparse.Namespace, client: PoliteHttpClient, config: dict[str, str]) -> dict[str, Any]:
    if args.clear_breaker:
        client.clear_breaker(args.clear_breaker)

    report: dict[str, Any] = {
        "version": VERSION,
        "cache_dir": str(client.cache_dir),
        "config": {
            "LOC_USER_AGENT": mask_user_agent(config.get("LOC_USER_AGENT")),
            "DPLA_API_KEY": mask_secret(config.get("DPLA_API_KEY")),
            "HF_TOKEN": mask_secret(config.get("HF_TOKEN")),
        },
        "direct_loc_api_ready": bool(config.get("LOC_USER_AGENT")),
        "dpla_ready": bool(config.get("DPLA_API_KEY")),
        "cached_files": sorted(p.name for p in client.cache_dir.glob("*.csv")),
        "hosts": client.host_status(),
    }
    if args.probe:
        probes: dict[str, Any] = {}
        targets = [
            ("sanborn_s3", f"{SANBORN_S3_BASE}/?list-type=2&delimiter=/&max-keys=1", None),
            ("labs_portal", "https://data.labs.loc.gov/packages/", None),
            ("sru_catalog", f"{LOC_SRU_URL}?version=1.1&operation=searchRetrieve&query=dc.title=Sanborn&maximumRecords=1", None),
            ("id_loc", f"{LOC_ID_BASE}/names/suggest2/?q=Lincoln&count=1", None),
            ("ia_loc", f"{IA_ADV_SEARCH}?q=collection%3Alibrary_of_congress&rows=1&output=json", None),
        ]
        if config.get("DPLA_API_KEY"):
            targets.append(
                ("dpla", f"{DPLA_API_BASE}?q=Sanborn&page_size=1", {"Authorization": config["DPLA_API_KEY"]})
            )
        for name, url, hdrs in targets:
            try:
                st, _, _ = client.fetch(url, headers=hdrs, timeout=15, max_bytes=1024)
                probes[name] = {"ok": True, "http": st}
            except Exception as e:
                probes[name] = {"ok": False, "error": str(e)}
        if args.probe_loc_api:
            try:
                st, _, _ = client.fetch(
                    "https://www.loc.gov/item/sanborn08131_011/?fo=json",
                    headers={"Accept": "application/json"},
                    use_loc_ua=True,
                    timeout=30,
                    max_bytes=2048,
                )
                probes["www_loc_gov"] = {"ok": True, "http": st}
            except Exception as e:
                probes["www_loc_gov"] = {"ok": False, "error": str(e)}
        report["probes"] = probes
    return report


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="loc_archive_cli.py",
        description="Ethical, stdlib-only CLI for Library of Congress open data, mirrors, DPLA, and allowlisted APIs.",
    )
    p.add_argument("--env-file", help="Path to .env file (default: auto-discover from cwd / git root)")
    p.add_argument("--cache-dir", help="Directory for cached metadata CSVs and rate-limit state")
    p.add_argument("--output", help="Write JSON output to file instead of stdout")

    sub = p.add_subparsers(dest="command", required=True)

    # doctor
    d = sub.add_parser("doctor", help="Inspect config, cache, circuit breakers, and optionally probe open hosts")
    d.add_argument("--probe", action="store_true", help="Run single read-only probes against open zero-CF endpoints")
    d.add_argument("--probe-loc-api", action="store_true", help="Also probe www.loc.gov (requires LOC_USER_AGENT)")
    d.add_argument("--clear-breaker", metavar="HOST", help="Clear circuit breaker state for a host after approval/cooldown")

    # sanborn
    sb = sub.add_parser("sanborn", help="Search & download Sanborn Maps from LoC AWS Open Data S3 (zero Cloudflare)")
    sb.add_argument("--state", help="State name (e.g., Iowa, 'New York', Pennsylvania)")
    sb.add_argument("--city", help="City/town substring")
    sb.add_argument("--county", help="County substring")
    sb.add_argument("--query", help="Free-text substring")
    sb.add_argument("--year-from", type=int)
    sb.add_argument("--year-to", type=int)
    sb.add_argument("--limit", type=int, default=20)
    sb.add_argument("--refresh-cache", action="store_true")
    sb.add_argument("--list-sheets", metavar="SANBORN_ID", help="List S3 sheet JPEGs for a sanborn_id (requires --state)")
    sb.add_argument("--download-dir", help="Download listed sheet JPEGs to this folder")
    sb.add_argument("--max-sheets", type=int, help="Cap number of sheets downloaded with --download-dir")

    # labs
    lb = sub.add_parser("labs", help="Search LC Labs Open Data Packages (zero Cloudflare)")
    lb.add_argument("package", choices=["list", *LABS_PACKAGES.keys()])
    lb.add_argument("--query", help="Space-separated keywords (all must match)")
    lb.add_argument("--state", help="State filter")
    lb.add_argument("--city", help="City/locality filter")
    lb.add_argument("--year-from", type=int)
    lb.add_argument("--year-to", type=int)
    lb.add_argument("--limit", type=int, default=20)
    lb.add_argument("--refresh-cache", action="store_true")

    # sru
    sr = sub.add_parser("sru", help="Query official LoC MARC21 SRU Catalog API (lx2.loc.gov)")
    sr.add_argument("--query", help="Plain keywords or raw CQL expression")
    sr.add_argument("--title", help="Title filter (dc.title)")
    sr.add_argument("--author", help="Author/creator filter (dc.creator)")
    sr.add_argument("--subject", help="Subject filter (dc.subject)")
    sr.add_argument("--place", help="Geographic subject filter")
    sr.add_argument("--start", type=int, default=1)
    sr.add_argument("--limit", type=int, default=10)

    # id-suggest
    ids = sub.add_parser("id-suggest", help="Search LoC Linked Data authority headings (id.loc.gov)")
    ids.add_argument("--query", required=True)
    ids.add_argument("--scheme", default="names", choices=["names", "subjects", "geographicAreas"])
    ids.add_argument("--limit", type=int, default=10)

    # iiif
    ii = sub.add_parser("iiif", help="Inspect or download images from LoC IIIF (tile.loc.gov/image-services/iiif)")
    ii.add_argument("service", help="LoC IIIF base URL or service ID")
    ii.add_argument("--region", default="full", help="IIIF region (default: full)")
    ii.add_argument("--size", default="full", help="IIIF size (e.g., full, pct:25, 1600,)")
    ii.add_argument("--rotation", default="0")
    ii.add_argument("--format", default="jpg", choices=["jpg", "png"])
    ii.add_argument("--download", help="Save image to this file path (verified with magic bytes)")

    # dpla
    dp = sub.add_parser("dpla", help="Query Digital Public Library of America API v2 (uses DPLA_API_KEY)")
    dp.add_argument("--query", help="Search keywords")
    dp.add_argument("--provider", help="Provider filter (e.g., 'Library of Congress')")
    dp.add_argument("--state", help="State filter")
    dp.add_argument("--type", help="Resource type (image, text, sound, moving image)")
    dp.add_argument("--year-from", type=int)
    dp.add_argument("--year-to", type=int)
    dp.add_argument("--limit", type=int, default=15)
    dp.add_argument("--page", type=int, default=1)

    # ia-loc
    ia = sub.add_parser("ia-loc", help="Search Internet Archive's Library of Congress mirror (166k+ items)")
    ia.add_argument("--query", help="Search expression or inside-book query")
    ia.add_argument("--mediatype", help="e.g., texts, image, audio")
    ia.add_argument("--year-from", type=int)
    ia.add_argument("--year-to", type=int)
    ia.add_argument("--limit", type=int, default=15)
    ia.add_argument("--page", type=int, default=1)
    ia.add_argument("--fulltext-item", help="Search inside a specific IA identifier via full-text OCR")

    # american-stories
    am = sub.add_parser("american-stories", help="Browse/search Harvard AmericanStories (Chronicling America 1770-1964)")
    am.add_argument("--list-years", action="store_true", help="List available yearly tarballs and sizes")
    am.add_argument("--year", type=int, help="Target year (1770-1964)")
    am.add_argument("--year-from", type=int)
    am.add_argument("--year-to", type=int)
    am.add_argument("--download-year", action="store_true", help="Download the requested year tarball into local cache")
    am.add_argument("--query", help="Space-separated keywords to search inside the cached year tarball")
    am.add_argument("--newspaper", help="Optional newspaper name/LCCN substring filter")
    am.add_argument("--limit", type=int, default=20)

    # loc-api (strictly gated on LOC_USER_AGENT)
    la = sub.add_parser("loc-api", help="Direct www.loc.gov JSON API (requires approved LOC_USER_AGENT)")
    la.add_argument("--collection", help="Collection slug (e.g., sanborn-maps, chronicling-america, civil-war-maps)")
    la.add_argument("--item-id", help="Specific LoC item ID (e.g., 2018653939)")
    la.add_argument("--query", help="Search query")
    la.add_argument("--dates", help="Date range YYYY/YYYY")
    la.add_argument("--fa", action="append", help="Facet filter (repeatable, e.g., location:iowa)")
    la.add_argument("--limit", type=int, default=15)
    la.add_argument("--page", type=int, default=1)

    # chronam (strictly gated on LOC_USER_AGENT)
    ca = sub.add_parser("chronam", help="Chronicling America via www.loc.gov JSON API (requires approved LOC_USER_AGENT)")
    ca.add_argument("--query", required=True, help="Newspaper search query")
    ca.add_argument("--state", help="U.S. state name (e.g., Iowa)")
    ca.add_argument("--lccn", help="Newspaper title LCCN (e.g., sn83025182)")
    ca.add_argument("--date-from", help="Start year or YYYY-MM-DD")
    ca.add_argument("--date-to", help="End year or YYYY-MM-DD")
    ca.add_argument("--limit", type=int, default=15)
    ca.add_argument("--page", type=int, default=1)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = load_config(env_file=args.env_file)
    cache_dir = resolve_cache_dir(config, cli_cache_dir=args.cache_dir)
    gap_override = float(config["LOC_MIN_GAP_SECONDS"]) if config.get("LOC_MIN_GAP_SECONDS") else None
    client = PoliteHttpClient(
        cache_dir=cache_dir,
        loc_user_agent=config.get("LOC_USER_AGENT"),
        min_gap_override=gap_override,
    )

    try:
        if args.command == "doctor":
            data = cmd_doctor(args, client, config)
        elif args.command == "sanborn":
            data = cmd_sanborn(args, client)
        elif args.command == "labs":
            data = cmd_labs(args, client)
        elif args.command == "sru":
            data = cmd_sru(args, client)
        elif args.command == "id-suggest":
            data = cmd_id_suggest(args, client)
        elif args.command == "iiif":
            data = cmd_iiif(args, client)
        elif args.command == "dpla":
            data = cmd_dpla(args, client, config)
        elif args.command == "ia-loc":
            data = cmd_ia_loc(args, client)
        elif args.command == "american-stories":
            data = cmd_american_stories(args, client, config)
        elif args.command == "loc-api":
            data = cmd_loc_api(args, client)
        elif args.command == "chronam":
            data = cmd_chronam(args, client)
        else:
            parser.error(f"Unknown command: {args.command}")
            return 2
    except EthicalAccessError as e:
        print(json.dumps({"ok": False, "error_type": type(e).__name__, "error": str(e)}, indent=2), file=sys.stderr)
        return 2
    except Exception as e:
        print(json.dumps({"ok": False, "error_type": type(e).__name__, "error": str(e)}, indent=2), file=sys.stderr)
        return 1

    rendered = json.dumps(data, indent=2, ensure_ascii=False)
    if args.output:
        out_path = Path(args.output).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
