#!/usr/bin/env python3
"""Official free archive API client for NARA v2, GovInfo, NYPL, and Europeana.
Adapted from starl3xx/ethical-genealogy-agent-kit (MIT License) with locked host_state.json updates.

Zero-dependency Python 3.10+ stdlib CLI shared cleanly across all Git worktrees:
  - Automatically loads credentials from the primary repository's git-ignored .env
    via `git rev-parse --git-common-dir` (never duplicates secrets across worktrees).
  - Supports official free API keys to avoid anonymous throttling and bot blocks:
      * NARA_API_KEY       National Archives Catalog API v2 (Catalog_API@nara.gov)
      * GOVINFO_API_KEY    GovInfo API / api.data.gov (Private Laws & Serial Set)
        (or DATA_GOV_API_KEY)
      * NYPL_API_TOKEN     NYPL Digital Collections API (api.repo.nypl.org/sign_up)
      * EUROPEANA_API_KEY  Europeana Search & IIIF API (europeana.eu)
  - Also audits LOC_USER_AGENT and DPLA_API_KEY in `doctor` with full redaction.
  - Honors shared tools/coord.py host locks, enforces polite per-host pacing, and
    trips a 1-hour circuit breaker on HTTP 403/429. Never bypasses WAFs or limits.
  - On a cloud computer that adds keys on the way out, ARCHIVE_KEYS_BY_PROXY=NARA_API_KEY,NYPL_API_TOKEN
    makes the client send those requests without a key, so that the platform can add it.
  - Counts its own requests for each key and calendar month (UTC) in `api-usage.json` in the
    shared coordinator folder. The NARA key allows 10,000 requests a month, and a key that
    goes over is blocked until the 1st. `doctor` shows used and limit. At 80 % the tool warns,
    and at the limit it refuses before it sends. `.env` can set NARA_MONTHLY_LIMIT (the higher
    tier is 150,000) and NYPL_MONTHLY_LIMIT. For the other keys it only counts.
    The count knows only this tool on this computer: a request from another program is not in it.
  - Names a refusal by its kind (tools/refusals.py), so that nobody logs it as "not found".
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None  # type: ignore[assignment]

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refusals  # noqa: E402

VERSION = "1.0.0"

DEFAULT_UA = f"EthicalGenealogyArchiveAPIs/{VERSION} (non-commercial research; stdlib-python)"

MIN_HOST_GAP: dict[str, float] = {
    "catalog.archives.gov": 2.0,
    "api.govinfo.gov": 1.5,
    "api.repo.nypl.org": 1.5,
    "api.europeana.eu": 1.5,
}

BREAKER_COOLDOWN_SECONDS = 3600
BY_PROXY = "added-by-the-platform"
HIDDEN_REFUSAL_COOLDOWN_SECONDS = 300

KEY_SPECS: list[dict[str, str]] = [
    {
        "env": "LOC_USER_AGENT",
        "name": "Library of Congress JSON API (www.loc.gov)",
        "signup": "Send one email to compdataservices@ask.loc.gov and wait (the web form https://ask.loc.gov/dataservices was closed on 2026-12-28)",
        "tool": "tools/loc_bridge.py",
    },
    {
        "env": "DPLA_API_KEY",
        "name": "Digital Public Library of America (DPLA v2)",
        "signup": "Instant free key: curl -X POST https://api.dp.la/v2/api_key/you@example.com",
        "tool": "tools/loc_bridge.py dpla",
    },
    {
        "env": "NARA_API_KEY",
        "name": "National Archives Catalog API v2 (10,000 req/month)",
        "signup": "Free key: email Catalog_API@nara.gov requesting a Catalog API v2 key for non-commercial genealogy research",
        "tool": "tools/archive_apis.py nara",
    },
    {
        "env": "GOVINFO_API_KEY",
        "alt": "DATA_GOV_API_KEY",
        "name": "GovInfo API / api.data.gov (Private Laws PLAW & Congressional Serial Set)",
        "signup": "Instant free 40-char key: https://api.data.gov/signup/ (also works for Smithsonian Open Access & NPS)",
        "tool": "tools/archive_apis.py govinfo",
    },
    {
        "env": "NYPL_API_TOKEN",
        "name": "NYPL Digital Collections API (NYC directories, maps & historical photos)",
        "signup": "Free token (10,000 default request limit): https://api.repo.nypl.org/sign_up — requires Username, Password, Email, Application Name/Description (e.g., personal non-commercial genealogical research), and accepting NYPL API Terms & Conditions",
        "tool": "tools/archive_apis.py nypl",
    },
    {
        "env": "EUROPEANA_API_KEY",
        "name": "Europeana Search & IIIF API (European archives, newspapers & photos)",
        "signup": "Two-step free key: (1) create an account at https://www.europeana.eu/, then (2) register separately for an API key at https://www.europeana.eu/en/account/api-keys",
        "tool": "tools/archive_apis.py europeana",
    },
]


class ArchiveApiError(RuntimeError):
    """Raised on ethical guardrails, missing keys, or circuit-breaker trips."""

    kind = ""  # the kind of refusal, as tools/refusals.py names it, or nothing


class CircuitBreakerOpenError(ArchiveApiError):
    """Raised when a host is cooling down after HTTP 403/429."""


class MonthlyLimitError(ArchiveApiError):
    """Raised before a request that would go over the monthly limit of a key."""


def find_git_common_dir(start: Path) -> Path | None:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(start), "rev-parse", "--git-common-dir"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if not out:
            return None
        p = Path(out)
        if not p.is_absolute():
            p = (start / p).resolve()
        return p
    except Exception:
        return None


def find_git_common_root(start: Path) -> Path | None:
    common = find_git_common_dir(start)
    if not common:
        return None
    return common.parent


def parse_dotenv_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return values
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip()
        if not key or not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        values[key] = val
    return values


def load_config(env_file: str | None = None, cwd: Path | None = None) -> dict[str, str]:
    """Load archive credentials from process env and .env files across Git worktrees."""
    base = (cwd or Path.cwd()).resolve()
    candidates: list[Path] = []
    if env_file:
        candidates.append(Path(env_file).expanduser().resolve())
    elif os.environ.get("ARCHIVE_ENV_FILE"):
        candidates.append(Path(os.environ["ARCHIVE_ENV_FILE"]).expanduser().resolve())
    else:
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
    ordered: list[Path] = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            ordered.append(c)
    for path in reversed(ordered):
        merged.update(parse_dotenv_file(path))

    for key in (
        "LOC_USER_AGENT",
        "DPLA_API_KEY",
        "NARA_API_KEY",
        "GOVINFO_API_KEY",
        "DATA_GOV_API_KEY",
        "NYPL_API_TOKEN",
        "EUROPEANA_API_KEY",
        "ARCHIVE_API_CACHE_DIR",
        "NARA_MONTHLY_LIMIT",
        "NYPL_MONTHLY_LIMIT",
    ):
        if os.environ.get(key):
            merged[key] = os.environ[key]

    return merged


def with_proxy_keys(config: dict[str, str]) -> dict[str, str]:
    """Mark the keys that the platform adds to each request. A key that is here already wins."""
    names = {n.strip() for n in os.environ.get("ARCHIVE_KEYS_BY_PROXY", "").split(",")}
    known = {"NARA_API_KEY", "GOVINFO_API_KEY", "DATA_GOV_API_KEY", "NYPL_API_TOKEN", "EUROPEANA_API_KEY"}
    return {**config, **{n: BY_PROXY for n in names & known if not config.get(n, "").strip()}}


def without_proxy_keys(url: str, headers: dict[str, str]) -> tuple[str, dict[str, str]]:
    headers = {k: v for k, v in headers.items() if BY_PROXY not in v}
    parts = urllib.parse.urlsplit(url)
    if BY_PROXY in parts.query:
        pairs = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if v != BY_PROXY]
        url = urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(pairs)))
    return url, headers


def mask_secret(val: str) -> str:
    """Never expose any characters of a secret API key or token."""
    cleaned = (val or "").strip()
    if cleaned == BY_PROXY:
        return "added by the platform"
    if not cleaned:
        return "unset"
    return f"set ({len(cleaned)} chars, redacted)"


def redact_url(url: str) -> str:
    """Strip sensitive query params (wskey, api_key, token) from any logged URL."""
    parts = urllib.parse.urlsplit(url)
    if not parts.query:
        return url
    pairs = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    safe = [
        (k, "REDACTED" if k.lower() in ("wskey", "api_key", "apikey", "token", "key") else v)
        for k, v in pairs
    ]
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(safe), parts.fragment)
    )


def default_cache_dir(config: dict[str, str], override: str | None = None) -> Path:
    if override:
        p = Path(override).expanduser().resolve()
    elif config.get("ARCHIVE_API_CACHE_DIR"):
        p = Path(config["ARCHIVE_API_CACHE_DIR"]).expanduser().resolve()
    else:
        git_root = find_git_common_root(Path.cwd())
        base = git_root or Path.cwd()
        p = base / ".cache" / "archive-apis"
    p.mkdir(parents=True, exist_ok=True)
    return p


def coord_host_lock_reason(host: str, cwd: Path | None = None) -> str | None:
    """Honor shared tools/coord.py site locks if present."""
    override = os.environ.get("GENEALOGY_COORD_DIR", "").strip()
    if override:
        turns = Path(override).expanduser().resolve() / "research-log" / "turns"
    else:
        common = find_git_common_dir(cwd or Path.cwd())
        if not common:
            return None
        turns = common / "genealogy-coord" / "research-log" / "turns"
    state_file = turns / f"{host.lower()}.json"
    if not state_file.is_file():
        return None
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    refusals = int(state.get("refusals", 0) or 0)
    until = float(state.get("until", 0) or 0)
    why = str(state.get("why", "")).strip()
    if refusals > 1:
        return f"LOCKED ({refusals}x: {why})"
    if until > time.time():
        rem = int(until - time.time())
        return f"CLOSED ({rem}s remaining: {why})"
    return None


# ---------------------------------------------------------------------------
# A monthly count for each key
# ---------------------------------------------------------------------------
SERVICES = {"NARA_API_KEY": "nara", "GOVINFO_API_KEY": "govinfo", "NYPL_API_TOKEN": "nypl", "EUROPEANA_API_KEY": "europeana"}
SERVICE_NAMES = {"nara": "NARA", "govinfo": "GovInfo", "nypl": "NYPL", "europeana": "Europeana"}
MONTHLY_LIMITS: dict[str, tuple[str, int]] = {"nara": ("NARA_MONTHLY_LIMIT", 10_000), "nypl": ("NYPL_MONTHLY_LIMIT", 10_000)}  # the others: count only
WARN_FROM = 0.8
INSTEAD = {
    "nara": "Until then, search https://catalog.archives.gov by hand, or put the search on the human desk (python3 tools/desk.py ask). "
            "For a large project, ask Catalog_API@nara.gov for the higher tier (150,000 a month), and then set NARA_MONTHLY_LIMIT=150000 in .env.",
    "nypl": "Until then, search https://digitalcollections.nypl.org by hand, or put the search on the human desk (python3 tools/desk.py ask). "
            "If NYPL gave your token a higher limit, set NYPL_MONTHLY_LIMIT in .env.",
}


def coord_folder(cwd: Path | None = None) -> Path:
    """The shared coordinator folder, where tools/coord.py keeps its files too."""
    override = os.environ.get("GENEALOGY_COORD_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    here = (cwd or Path.cwd()).resolve()
    common = find_git_common_dir(here)
    return common / "genealogy-coord" if common else here / ".genealogy-coord"


def month_of(now: float) -> tuple[str, str]:
    """The calendar month in UTC, such as 2026-12, and the day on which the next one starts."""
    t = time.gmtime(now)
    return f"{t.tm_year:04d}-{t.tm_mon:02d}", f"{t.tm_year + t.tm_mon // 12:04d}-{t.tm_mon % 12 + 1:02d}-01"


def monthly_limits(config: dict[str, str]) -> dict[str, int]:
    """The limit of each key that has one. A value in .env that is no whole number above zero does not count."""
    given = {service: re.sub(r"[,._ ](?=\d{3}(?:\D|$))", "", config.get(env, "").strip()) for service, (env, _) in MONTHLY_LIMITS.items()}  # 150,000 or 150.000
    return {service: int(given[service]) if re.fullmatch(r"[0-9]+", given[service]) and int(given[service]) > 0 else usual
            for service, (_, usual) in MONTHLY_LIMITS.items()}


@contextlib.contextmanager
def usage_file(cwd: Path | None = None, write: bool = False) -> Iterator[dict[str, dict[str, int]]]:
    """{month: {service: requests}} behind a lock, because two agents can call at the same time.
    A damaged file stops the request: without the count, nobody knows how much of the month is left."""
    folder = coord_folder(cwd)
    path = folder / "api-usage.json"
    if not write and not path.is_file():  # nothing was counted yet, and a look makes no folder
        yield {}
        return
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "api-usage.lock", "a+", encoding="utf-8") as lock:
        if fcntl is not None:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        try:
            data: Any = {}
            if path.is_file():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except ValueError:
                    data = None
            counts = [n for v in data.values() for n in (v.values() if isinstance(v, dict) else [None])] if isinstance(data, dict) else [None]
            if any(not isinstance(n, int) or isinstance(n, bool) or n < 0 for n in counts):  # a count that is no whole number is no count
                raise ArchiveApiError(f"{path.name} in the coordinator folder is damaged, so nobody knows how many requests are left "
                                      "this month. Repair it or move it away, then try again.")
            yield data
            if write:
                tmp = path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                tmp.replace(path)
        finally:
            if fcntl is not None:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def count_request(service: str, limit: int | None, now: float, cwd: Path | None = None) -> int:
    """Count one request of this month, and give the new number. At the limit it counts nothing and refuses."""
    month, again = month_of(now)
    with usage_file(cwd, write=True) as data:
        used = int(data.get(month, {}).get(service, 0) or 0)
        if limit and used >= limit:
            raise MonthlyLimitError(
                f"The {SERVICE_NAMES[service]} key has used {used:,} of {limit:,} requests in {month}, by the count of this tool. "
                f"This request was not sent, because a key that goes over is blocked until the 1st. The count starts again on {again} (UTC). "
                + INSTEAD.get(service, "Until then, put the search on the human desk: python3 tools/desk.py ask."))
        data.setdefault(month, {})[service] = used + 1
    if limit and used + 1 >= WARN_FROM * limit:
        print(f"WARNING: the {SERVICE_NAMES[service]} key has used {used + 1:,} of {limit:,} requests in {month} ({100 * (used + 1) // limit} %). "
              f"At {limit:,} this tool stops. The count starts again on {again} (UTC). Keep the rest for the searches that matter most.", file=sys.stderr)
    return used + 1


def usage_report(config: dict[str, str], now: float, cwd: Path | None = None) -> dict[str, Any]:
    """Used and limit of each key in this month, for `doctor`."""
    month, again = month_of(now)
    limits = monthly_limits(config)
    try:
        with usage_file(cwd) as data:
            used = {k: int(v or 0) for k, v in data.get(month, {}).items()}
    except ArchiveApiError as err:
        return {"error": str(err)}
    return {service: {"month": month, "used": used.get(service, 0), "limit": limits.get(service),
                      "left": max(0, limits[service] - used.get(service, 0)) if service in limits else None, "starts_again": again}
            for service in SERVICE_NAMES}


class PoliteApiClient:
    """Rate-limited, circuit-breaker-guarded stdlib HTTP JSON client."""

    def __init__(
        self,
        cache_dir: Path,
        transport: Any = None,
        clock: Any = None,
        sleeper: Any = None,
        cwd: Path | None = None,
        limits: dict[str, int] | None = None,
    ) -> None:
        self.limits = limits if limits is not None else monthly_limits({})
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.cache_dir / "host_state.json"
        self.transport = transport
        self.clock = clock or time.time
        self.sleeper = sleeper or time.sleep
        self.cwd = cwd or Path.cwd()

    def _read_state(self) -> dict[str, Any]:
        if not self.state_file.is_file():
            return {}
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write_state(self, state: dict[str, Any]) -> None:
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.state_file)

    def check_breakers(self, host: str) -> None:
        coord_lock = coord_host_lock_reason(host, cwd=self.cwd)
        if coord_lock:
            raise CircuitBreakerOpenError(
                f"{host} is currently {coord_lock} in tools/coord.py. Refusing request."
            )
        state = self._read_state().get(host, {})
        blocked_until = float(state.get("blocked_until", 0) or 0)
        now = float(self.clock())
        if blocked_until > now:
            rem = int(blocked_until - now)
            reason = state.get("reason", "rate limit or access restriction")
            raise CircuitBreakerOpenError(
                f"Circuit breaker open for {host} ({rem}s left: {reason}). "
                f"Wait for cooldown or clear {self.state_file}."
            )

    @contextlib.contextmanager
    def _locked_state(self, write: bool = True) -> Iterator[dict[str, Any]]:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_file.with_suffix(".lock"), "a+", encoding="utf-8") as lock:
            if fcntl is not None:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            try:
                state = self._read_state()
                yield state
                if write:
                    self._write_state(state)
            finally:
                if fcntl is not None:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def _pace(self, host: str) -> None:
        min_gap = MIN_HOST_GAP.get(host, 1.0)
        with self._locked_state(write=True) as state:
            last = float(state.get(host, {}).get("last_request", 0) or 0)
            now = float(self.clock())
            wait = (last + min_gap) - now
            if wait > 0:
                self.sleeper(wait)
            state.setdefault(host, {})["last_request"] = float(self.clock())

    def _trip(self, host: str, reason: str, cooldown: int = BREAKER_COOLDOWN_SECONDS) -> None:
        with self._locked_state(write=True) as state:
            entry = state.setdefault(host, {})
            entry["blocked_until"] = float(self.clock()) + cooldown
            entry["reason"] = reason

    def request_json(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        timeout: int = 30,
        service: str = "",
    ) -> dict[str, Any]:
        """`service` names the key that this request uses (nara, govinfo, nypl, europeana), for the monthly count."""
        host = urllib.parse.urlsplit(url).hostname or ""
        self.check_breakers(host)
        if service:  # a request that a breaker stopped is not sent, so it is not counted
            count_request(service, self.limits.get(service), float(self.clock()), self.cwd)
        self._pace(host)

        req_headers = {
            "User-Agent": DEFAULT_UA,
            "Accept": "application/json",
            **(headers or {}),
        }
        url, req_headers = without_proxy_keys(url, req_headers)
        payload: bytes | None = None
        if json_body is not None:
            payload = json.dumps(json_body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")

        if self.transport is not None:
            status, resp_headers, body_bytes = self.transport(
                url, method=method, headers=req_headers, body=payload, timeout=timeout
            )
            return self._handle_response(host, url, status, resp_headers, body_bytes)

        req = urllib.request.Request(url, data=payload, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                hdrs = {k.lower(): v for k, v in resp.headers.items()}
                body = resp.read()
                return self._handle_response(host, url, status, hdrs, body)
        except urllib.error.HTTPError as err:
            hdrs = {k.lower(): v for k, v in (err.headers.items() if err.headers else [])}
            body = err.read() if hasattr(err, "read") else b""
            return self._handle_response(host, url, err.code, hdrs, body)
        except urllib.error.URLError as err:
            raise ArchiveApiError(f"Network error contacting {host}: {err.reason}") from err

    def _handle_response(
        self,
        host: str,
        url: str,
        status: int,
        headers: dict[str, str],
        body: bytes,
    ) -> dict[str, Any]:
        norm_headers = {k.lower(): v for k, v in headers.items()}
        safe_url = redact_url(url)
        kind = refusals.name(status, body)
        if status in (403, 429):
            cf = norm_headers.get("cf-mitigated", "")
            reason = (
                f"HTTP {status} ({kind}: {cf or refusals.KINDS[kind]}) on {safe_url}"
            )
            retry_after = norm_headers.get("retry-after", "")
            cooldown = int(retry_after) if retry_after.isdigit() else BREAKER_COOLDOWN_SECONDS
            self._trip(host, reason, cooldown=max(60, cooldown))
            raise self._refused(kind, f"{reason}. Tripped circuit breaker; never bypass challenges or limits.")
        # Some catalogs (NARA's is one) sit behind a CDN that swaps a refusal for the
        # site's own web page and sends it as HTTP 200, so the status alone looks fine.
        if status == 200 and "error from cloudfront" in norm_headers.get("x-cache", "").lower():
            reason = f"Hidden refusal (web page sent as HTTP 200) on {safe_url}"
            self._trip(host, reason, cooldown=HIDDEN_REFUSAL_COOLDOWN_SECONDS)
            raise self._refused(
                kind or "blocked",
                f"{reason}. Check your API key in .env first: a missing or wrong key is the usual cause. "
                f"Paused this host for {HIDDEN_REFUSAL_COOLDOWN_SECONDS // 60} minutes.",
            )
        if status == 401:
            raise ArchiveApiError(
                f"HTTP 401 Unauthorized on {safe_url}. Check your API key/token in .env."
            )
        if status >= 400:
            snippet = body.decode("utf-8", errors="replace")[:220].strip()
            if kind and (status >= 500 or status in refusals.STATUS):  # a server error or a paywall: no breaker, but still no "not found"
                raise self._refused(kind, f"HTTP {status} from {host} ({safe_url}): {snippet}", ArchiveApiError)
            raise ArchiveApiError(f"HTTP {status} from {host} ({safe_url}): {snippet}")
        try:
            data = json.loads(body.decode("utf-8"))
        except ValueError as err:
            if kind:  # a web page in place of data, with the marks of a refusal
                reason = f"{refusals.KINDS[kind].capitalize()} in place of data on {safe_url}"
                self._trip(host, reason, cooldown=HIDDEN_REFUSAL_COOLDOWN_SECONDS)
                raise self._refused(kind, f"{reason}. Paused this host for {HIDDEN_REFUSAL_COOLDOWN_SECONDS // 60} minutes.") from err
            raise ArchiveApiError(f"Non-JSON response from {host} ({safe_url})") from err
        return data if isinstance(data, dict) else {"items": data}

    @staticmethod
    def _refused(kind: str, words: str, error: type[ArchiveApiError] = CircuitBreakerOpenError) -> ArchiveApiError:
        """A refusal with its kind, and with the way to log it: it is never a search that found nothing."""
        err = error(f"{words} This is a refusal ({kind}) and no \"not found\": log the search with "
                    f"`python3 tools/coord.py log search ... --result refused --kind {kind}`.")
        err.kind = kind
        return err


# ---------------------------------------------------------------------------
# Subcommand handlers
# ---------------------------------------------------------------------------
def get_govinfo_key(config: dict[str, str], demo: bool = False) -> str:
    key = (config.get("GOVINFO_API_KEY") or config.get("DATA_GOV_API_KEY") or "").strip()
    if key:
        return key
    if demo:
        return "DEMO_KEY"
    raise ArchiveApiError(
        "GOVINFO_API_KEY (or DATA_GOV_API_KEY) is not set in .env. "
        "Get an instant free 40-char key at https://api.data.gov/signup/ "
        "(or pass --demo to test with the throttled DEMO_KEY)."
    )


def cmd_doctor(args: argparse.Namespace, client: PoliteApiClient, config: dict[str, str]) -> dict[str, Any]:
    keys_report = []
    requests = usage_report(config, float(client.clock()), client.cwd)
    for spec in KEY_SPECS:
        primary = config.get(spec["env"], "").strip()
        alt_name = spec.get("alt", "")
        alt_val = config.get(alt_name, "").strip() if alt_name else ""
        active_val = primary or alt_val
        active_env = spec["env"] if primary else (alt_name if alt_val else spec["env"])
        keys_report.append(
            {
                "env": spec["env"],
                "alt_env": alt_name or None,
                "active_env": active_env if active_val else None,
                "configured": bool(active_val),
                "status": mask_secret(active_val),
                "name": spec["name"],
                "tool": spec["tool"],
                "signup": spec["signup"],
                "requests": requests.get(SERVICES.get(spec["env"], "")),  # of this month; none: this tool does not use the key
            }
        )

    probes: dict[str, Any] = {}
    if args.probe:
        if config.get("NARA_API_KEY"):
            try:
                res = client.request_json(
                    "https://catalog.archives.gov/api/v2/records/search?q=constitution&limit=1",
                    headers={"X-Api-Key": config["NARA_API_KEY"]},
                    service="nara",
                )
                probes["nara_v2"] = {"ok": True, "hits": res.get("body", {}).get("hits", {}).get("total", {}).get("value")}
            except Exception as err:
                probes["nara_v2"] = {"ok": False, "error": str(err)}
        else:
            probes["nara_v2"] = {"skipped": True, "reason": "NARA_API_KEY not set"}

        gk = (config.get("GOVINFO_API_KEY") or config.get("DATA_GOV_API_KEY") or "").strip()
        if gk or args.demo:
            try:
                res = client.request_json(
                    "https://api.govinfo.gov/collections",
                    headers={"X-Api-Key": gk or "DEMO_KEY"},
                    service="govinfo" if gk else "",
                )
                probes["govinfo"] = {
                    "ok": True,
                    "using_demo_key": not bool(gk),
                    "collections": len(res.get("collections", [])),
                }
            except Exception as err:
                probes["govinfo"] = {"ok": False, "error": str(err)}
        else:
            probes["govinfo"] = {"skipped": True, "reason": "GOVINFO_API_KEY / DATA_GOV_API_KEY not set"}

        if config.get("NYPL_API_TOKEN"):
            try:
                res = client.request_json(
                    "https://api.repo.nypl.org/api/v2/items/search?q=Brooklyn&per_page=1",
                    headers={"Authorization": f'Token token="{config["NYPL_API_TOKEN"]}"'},
                    service="nypl",
                )
                probes["nypl"] = {"ok": True, "numResults": res.get("nyplAPI", {}).get("response", {}).get("numResults")}
            except Exception as err:
                probes["nypl"] = {"ok": False, "error": str(err)}
        else:
            probes["nypl"] = {"skipped": True, "reason": "NYPL_API_TOKEN not set"}

        if config.get("EUROPEANA_API_KEY"):
            try:
                q = urllib.parse.urlencode({"query": "Amsterdam", "rows": 1, "wskey": config["EUROPEANA_API_KEY"]})
                res = client.request_json(f"https://api.europeana.eu/record/v2/search.json?{q}", service="europeana")
                probes["europeana"] = {"ok": bool(res.get("success", True)), "totalResults": res.get("totalResults")}
            except Exception as err:
                probes["europeana"] = {"ok": False, "error": str(err)}
        else:
            probes["europeana"] = {"skipped": True, "reason": "EUROPEANA_API_KEY not set"}

    return {
        "ok": True,
        "version": VERSION,
        "git_common_root": str(find_git_common_root(Path.cwd()) or ""),
        "configured_count": sum(1 for k in keys_report if k["configured"]),
        "total_keys": len(keys_report),
        "keys": keys_report,
        "requests_note": requests.get("error") or "`requests` counts what this tool sent on this computer in this calendar month (UTC). "
                         "A request from another program or computer is not in it. `limit` is null where the tool only counts.",
        **({"probes": probes} if args.probe else {}),
    }


def _extract_nara_hits(data: dict[str, Any], images: int | None = 5) -> tuple[int | None, list[dict[str, Any]]]:
    """The records of an answer. `images`: how many page images of each record to show, None for all of them."""
    body = data.get("body", data)
    hits_obj = body.get("hits", {}) if isinstance(body, dict) else {}
    total_raw = hits_obj.get("total")
    total = total_raw.get("value") if isinstance(total_raw, dict) else total_raw
    raw_hits = hits_obj.get("hits", []) if isinstance(hits_obj, dict) else []
    results: list[dict[str, Any]] = []
    for h in raw_hits:
        src = h.get("_source", {}) if isinstance(h, dict) else {}
        rec = src.get("record", src) if isinstance(src, dict) else {}
        naid = rec.get("naId") or h.get("_id")
        dig_objs = [
            {
                "url": dobj.get("objectUrl"),
                "type": dobj.get("objectType"),
                "filename": dobj.get("objectFilename"),
            }
            for dobj in (rec.get("digitalObjects") or [])
            if isinstance(dobj, dict) and dobj.get("objectUrl")
        ]
        results.append(
            {
                "naId": naid,
                "title": rec.get("title"),
                "level": rec.get("levelOfDescription"),
                "recordGroup": rec.get("ancestors", [{}])[0].get("recordGroupNumber")
                if isinstance(rec.get("ancestors"), list) and rec.get("ancestors")
                else None,
                "catalogUrl": f"https://catalog.archives.gov/id/{naid}" if naid else None,
                "imageCount": len(dig_objs),
                "digitalObjects": dig_objs[:images],
            }
        )
    return total, results


# NARA asks every program that uses the API to show this sentence, and asks: "Please do not cache or store any
# content returned by the API." https://www.archives.gov/research/catalog/help/api
NARA_NOTICE = (
    "This product uses the National Archives Catalog API but is not endorsed or certified by the "
    "National Archives and Records Administration."
)


def _image_number(text: str) -> int | None:
    if text.strip().lower() == "all":
        return None
    if not re.fullmatch(r"[0-9]{1,6}", text.strip()):
        raise argparse.ArgumentTypeError('give a number, or "all"')
    return int(text)


def _nara_notes(query: str, total: int | None, results: list[dict[str, Any]]) -> list[str]:
    """What a reader of this answer would otherwise get wrong."""
    notes = []
    if any(r["imageCount"] > len(r["digitalObjects"]) for r in results):
        notes.append("A record here has more page images than this answer shows: compare `imageCount` with the list. "
                     "For every page: --naid NUMBER --images all.")
    if not total and re.search(r"(?:^|\s)-", re.sub(r'"[^"]*"', '""', query)):
        notes.append('This is not a "not found". The catalog reads a hyphen after a space as "without this word". '
                     "Put a title that has hyphens in double quotes, or leave the hyphens out, and search again.")
    return notes


def cmd_nara(args: argparse.Namespace, client: PoliteApiClient, config: dict[str, str]) -> dict[str, Any]:
    api_key = config.get("NARA_API_KEY", "").strip()
    if not api_key and not args.fallback_v3:
        raise ArchiveApiError(
            "NARA_API_KEY is not set in .env. Request a free Catalog API v2 key "
            "(10,000 queries/month) by emailing Catalog_API@nara.gov, or pass --fallback-v3 "
            "to use the unauthenticated /proxy/v3/records/search endpoint."
        )

    params: dict[str, Any] = {"limit": max(1, min(args.limit, 100))}
    if args.naid:
        params["naId"] = args.naid
    elif args.query:
        params["q"] = args.query
    else:
        raise ArchiveApiError("Provide --query or --naid for NARA Catalog search.")
    if args.record_group:
        params["recordGroupNumber"] = args.record_group

    qs = urllib.parse.urlencode(params)
    if api_key:
        url = f"https://catalog.archives.gov/api/v2/records/search?{qs}"
        data = client.request_json(url, headers={"X-Api-Key": api_key}, service="nara")
        mode = "v2_authenticated"
    else:
        url = f"https://catalog.archives.gov/proxy/v3/records/search?{qs}"
        data = client.request_json(url)
        mode = "v3_unauthenticated_fallback"

    images = args.images if args.images != -1 else 100 if args.naid else 5
    total, results = _extract_nara_hits(data, images)
    notes = _nara_notes("" if args.naid else args.query, total, results)
    return {
        "ok": True,
        "archive": "NARA Catalog",
        "notice": NARA_NOTICE,
        **({"notes": notes} if notes else {}),
        "mode": mode,
        "query": args.query or f"naId:{args.naid}",
        "total": total,
        "returned": len(results),
        "results": results,
    }


def cmd_govinfo(args: argparse.Namespace, client: PoliteApiClient, config: dict[str, str]) -> dict[str, Any]:
    key = get_govinfo_key(config, demo=args.demo)
    query_parts = []
    if args.collection:
        query_parts.append(f"collection:{args.collection.upper()}")
    if args.query:
        query_parts.append(args.query)
    full_query = " ".join(query_parts).strip()
    if not full_query:
        raise ArchiveApiError("Provide --query (and optionally --collection PLAW|SERIALSET|STATUTE|CREC).")

    body = {
        "query": full_query,
        "pageSize": max(1, min(args.limit, 100)),
        "offsetMark": "*",
    }
    data = client.request_json(
        "https://api.govinfo.gov/search",
        method="POST",
        headers={"X-Api-Key": key},
        json_body=body,
        service="" if key == "DEMO_KEY" else "govinfo",
    )
    items = []
    for r in data.get("results", []):
        if not isinstance(r, dict):
            continue
        items.append(
            {
                "packageId": r.get("packageId"),
                "granuleId": r.get("granuleId"),
                "title": r.get("title"),
                "collection": r.get("collectionCode"),
                "dateIssued": r.get("dateIssued"),
                "resultLink": r.get("resultLink"),
                "download": r.get("download"),
            }
        )
    return {
        "ok": True,
        "archive": "GovInfo",
        "using_demo_key": key == "DEMO_KEY",
        "query": full_query,
        "total": data.get("count"),
        "returned": len(items),
        "results": items,
    }


def cmd_govinfo_package(args: argparse.Namespace, client: PoliteApiClient, config: dict[str, str]) -> dict[str, Any]:
    key = get_govinfo_key(config, demo=args.demo)
    pkg = urllib.parse.quote(args.package_id.strip(), safe="")
    url = f"https://api.govinfo.gov/packages/{pkg}/summary"
    data = client.request_json(url, headers={"X-Api-Key": key}, service="" if key == "DEMO_KEY" else "govinfo")
    return {
        "ok": True,
        "archive": "GovInfo",
        "packageId": data.get("packageId", args.package_id),
        "title": data.get("title"),
        "collectionCode": data.get("collectionCode"),
        "dateIssued": data.get("dateIssued"),
        "pages": data.get("pages"),
        "download": data.get("download"),
        "detailsLink": data.get("detailsLink"),
    }


def cmd_nypl(args: argparse.Namespace, client: PoliteApiClient, config: dict[str, str]) -> dict[str, Any]:
    token = config.get("NYPL_API_TOKEN", "").strip()
    if not token:
        raise ArchiveApiError(
            "NYPL_API_TOKEN is not set in .env. Register for a free NYPL Digital "
            "Collections API token at https://api.repo.nypl.org/sign_up."
        )
    params: dict[str, Any] = {
        "q": args.query,
        "per_page": max(1, min(args.limit, 100)),
        "page": max(1, args.page),
    }
    if args.field:
        params["field"] = args.field
    qs = urllib.parse.urlencode(params)
    url = f"https://api.repo.nypl.org/api/v2/items/search?{qs}"
    data = client.request_json(url, headers={"Authorization": f'Token token="{token}"'}, service="nypl")
    resp = data.get("nyplAPI", {}).get("response", {})
    raw_items = resp.get("result", [])
    if isinstance(raw_items, dict):
        raw_items = [raw_items]
    results = []
    for r in raw_items:
        if not isinstance(r, dict):
            continue
        uuid = r.get("uuid")
        results.append(
            {
                "uuid": uuid,
                "title": r.get("title"),
                "dateDigitized": r.get("dateDigitized"),
                "typeOfResource": r.get("typeOfResource"),
                "imageID": r.get("imageID"),
                "itemLink": r.get("itemLink")
                or (f"https://digitalcollections.nypl.org/items/{uuid}" if uuid else None),
            }
        )
    return {
        "ok": True,
        "archive": "NYPL Digital Collections",
        "query": args.query,
        "total": int(resp["numResults"]) if str(resp.get("numResults", "")).isdigit() else resp.get("numResults"),
        "returned": len(results),
        "results": results,
    }


def cmd_europeana(args: argparse.Namespace, client: PoliteApiClient, config: dict[str, str]) -> dict[str, Any]:
    key = config.get("EUROPEANA_API_KEY", "").strip()
    if not key:
        raise ArchiveApiError(
            "EUROPEANA_API_KEY is not set in .env. First create a free account at "
            "https://www.europeana.eu/, then register for an API key at "
            "https://www.europeana.eu/en/account/api-keys."
        )
    params: list[tuple[str, Any]] = [
        ("query", args.query),
        ("rows", max(1, min(args.limit, 100))),
        ("wskey", key),
    ]
    if args.country:
        params.append(("qf", f'COUNTRY:"{args.country}"'))
    if args.media:
        params.append(("qf", f"TYPE:{args.media.upper()}"))
    qs = urllib.parse.urlencode(params)
    url = f"https://api.europeana.eu/record/v2/search.json?{qs}"
    data = client.request_json(url, service="europeana")
    results = []
    for r in data.get("items", []):
        if not isinstance(r, dict):
            continue
        title = r.get("title")
        if isinstance(title, list):
            title = title[0] if title else ""
        results.append(
            {
                "id": r.get("id"),
                "title": title,
                "type": r.get("type"),
                "country": r.get("country"),
                "year": r.get("year"),
                "provider": r.get("dataProvider"),
                "guid": r.get("guid"),
                "preview": (r.get("edmPreview") or [None])[0]
                if isinstance(r.get("edmPreview"), list)
                else r.get("edmPreview"),
            }
        )
    return {
        "ok": True,
        "archive": "Europeana",
        "query": args.query,
        "total": data.get("totalResults"),
        "returned": len(results),
        "results": results,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--env-file", help="explicit .env file path (defaults to repo/worktree .env discovery)")
    p.add_argument("--cache-dir", help="directory for host pacing & circuit-breaker state")

    sub = p.add_subparsers(dest="command", required=True)

    a = sub.add_parser("doctor", help="audit all 6 official free archive keys in .env (redacted)")
    a.add_argument("--probe", action="store_true", help="send 1 read-only check to each configured API")
    a.add_argument("--demo", action="store_true", help="with --probe, also check GovInfo via DEMO_KEY")

    a = sub.add_parser("nara", help="query National Archives Catalog API v2 (X-Api-Key)")
    a.add_argument("--query", "-q", help="search query string")
    a.add_argument("--naid", help="exact National Archives Identifier (NAID)")
    a.add_argument("--record-group", help="filter by NARA Record Group number (e.g. 15, 29, 85)")
    a.add_argument("--limit", type=int, default=10)
    a.add_argument("--images", type=_image_number, default=-1, metavar="N|all",
                   help="page images to show for each record (default: 5 for a search, 100 with --naid); `imageCount` always says how many there are")
    a.add_argument("--fallback-v3", action="store_true", help="use unauthenticated /proxy/v3/ when NARA_API_KEY is unset")

    a = sub.add_parser("govinfo", help="search GovInfo Private Laws (PLAW) & Congressional Serial Set")
    a.add_argument("--query", "-q", required=True, help="search terms (e.g. '\"John Doe\"' or 'pension relief')")
    a.add_argument("--collection", help="collection code: PLAW, SERIALSET, STATUTE, CREC, BILLS")
    a.add_argument("--limit", type=int, default=10)
    a.add_argument("--demo", action="store_true", help="use throttled DEMO_KEY if GOVINFO_API_KEY is unset")

    a = sub.add_parser("govinfo-package", help="fetch metadata & PDF/XML links for a GovInfo packageId")
    a.add_argument("package_id", help="e.g. STATUTE-60 or PLAW-109publ1")
    a.add_argument("--demo", action="store_true", help="use throttled DEMO_KEY if GOVINFO_API_KEY is unset")

    a = sub.add_parser("nypl", help="search NYPL Digital Collections API v2 (NYC directories, maps, photos)")
    a.add_argument("--query", "-q", required=True, help="search terms (e.g. 'Brooklyn city directory 1890')")
    a.add_argument("--field", help="optional metadata field filter (e.g. title, place, topic)")
    a.add_argument("--page", type=int, default=1)
    a.add_argument("--limit", type=int, default=10)

    a = sub.add_parser("europeana", help="search Europeana Search API v2 (European archives & newspapers)")
    a.add_argument("--query", "-q", required=True, help="search terms")
    a.add_argument("--country", help="optional country filter (e.g. Netherlands, Ireland, United Kingdom)")
    a.add_argument("--media", choices=["TEXT", "IMAGE", "SOUND", "VIDEO"], help="filter by media type")
    a.add_argument("--limit", type=int, default=10)

    return p


def main(argv: list[str] | None = None, *, transport: Any = None, clock: Any = None, sleeper: Any = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = with_proxy_keys(load_config(env_file=args.env_file))
    cache_dir = default_cache_dir(config, override=args.cache_dir)
    client = PoliteApiClient(cache_dir, transport=transport, clock=clock, sleeper=sleeper, limits=monthly_limits(config))

    handlers = {
        "doctor": cmd_doctor,
        "nara": cmd_nara,
        "govinfo": cmd_govinfo,
        "govinfo-package": cmd_govinfo_package,
        "nypl": cmd_nypl,
        "europeana": cmd_europeana,
    }
    try:
        result = handlers[args.command](args, client, config)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except ArchiveApiError as err:
        print(
            json.dumps(
                {"ok": False, "error_type": type(err).__name__, "error": str(err), **({"refusal": err.kind} if err.kind else {})},
                indent=2,
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
