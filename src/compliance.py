"""Compliance gates: robots.txt, allowlists, and skip reasons.

Live HTTP is denied unless every check below passes.
Unknown or login-gated paths are skipped. CAPTCHA and bot-evasion are not implemented.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.robotparser import RobotFileParser

from config import BASE_URL, Settings

logger = logging.getLogger(__name__)

ROBOTS_URL = f"{BASE_URL}/robots.txt"
TERMS_URL = f"{BASE_URL}/pages/terms_user"
ROBOTS_CACHE_MAX_AGE = timedelta(hours=24)

# Paths that must never be requested, even if robots.txt parsing is incomplete.
DENY_PATH_PREFIXES: tuple[str, ...] = (
    "/login",
    "/smartphone/login",
    "/register",
    "/smartphone/register",
    "/mypage",
    "/message",
    "/talkrooms",
    "/orders",
    "/smartphone/orders",
    "/ratings",
    "/smartphone/ratings",
    "/points",
    "/smartphone/points",
    "/follows",
    "/smartphone/follows",
    "/customize",
    "/offers",
    "/direct_offers",
    "/customize_offers",
    "/samples",
    "/smartphone/samples",
    "/bankcodes",
    "/service_receipts",
    "/smartphone/direct_messages",
    "/smartphone/revenues",
    "/services/add",
    "/services/new_open",
    "/web-vitals",
    "/tags/",
    "/magazine/wp-admin/",
)

# Fail-closed: only these public page shapes are treated as in-scope.
ALLOWED_PATH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^/robots\.txt$"),
    re.compile(r"^/search$"),
    re.compile(r"^/services/\d+$"),
    re.compile(r"^/categories/\d+(?:/\d+)?$"),
)

DISALLOWED_QUERY_KEYS = frozenset({"a8", "_rsc"})


@dataclass
class FetchDecision:
    allowed: bool
    reason: str
    url: str


class ComplianceGuard:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._parser: RobotFileParser | None = None
        self._robots_loaded_at: datetime | None = None
        self._robots_error: str | None = None

    def reset(self) -> None:
        self._parser = None
        self._robots_loaded_at = None
        self._robots_error = None

    def ensure_robots(self, fetcher) -> bool:
        """Load robots.txt via the provided fetcher callback. Fail closed on error."""
        if self._parser is not None and self._robots_loaded_at is not None:
            if datetime.now(timezone.utc) - self._robots_loaded_at < ROBOTS_CACHE_MAX_AGE:
                return True
        try:
            status, body = fetcher(ROBOTS_URL, respect_robots=False)
        except Exception as exc:  # noqa: BLE001 - must fail closed
            self._robots_error = f"robots.txt fetch failed: {exc}"
            logger.error(self._robots_error)
            return False
        if status != 200 or not body:
            self._robots_error = f"robots.txt HTTP {status} or empty body"
            logger.error(self._robots_error)
            return False
        parser = RobotFileParser()
        parser.parse(body.splitlines())
        self._parser = parser
        self._robots_loaded_at = datetime.now(timezone.utc)
        self._robots_error = None
        cache_path = self.settings.data_raw_dir / "robots.txt"
        try:
            self.settings.data_raw_dir.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(body, encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not cache robots.txt: %s", exc)
        logger.info("Loaded robots.txt (%s bytes)", len(body.encode("utf-8", errors="ignore")))
        return True

    def decide(self, url: str) -> FetchDecision:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"}:
            return FetchDecision(False, "unsupported_scheme", url)
        host = (parsed.hostname or "").lower()
        if host not in {"coconala.com", "www.coconala.com"}:
            return FetchDecision(False, "host_not_in_scope", url)

        path = parsed.path or "/"
        if path != "/" and path.endswith("/"):
            path = path.rstrip("/")

        for prefix in DENY_PATH_PREFIXES:
            if path == prefix.rstrip("/") or path.startswith(prefix):
                return FetchDecision(False, f"hard_deny_prefix:{prefix}", url)

        query = parse_qs(parsed.query, keep_blank_values=True)
        for key in DISALLOWED_QUERY_KEYS:
            if key in query:
                return FetchDecision(False, f"disallowed_query:{key}", url)
        if "technique_ids" in query and len(query.get("technique_ids", [])) >= 2:
            return FetchDecision(False, "disallowed_query:technique_ids_repeat", url)

        if not any(pattern.match(path) for pattern in ALLOWED_PATH_PATTERNS):
            return FetchDecision(False, "path_not_in_allowlist", url)

        if self._parser is not None:
            try:
                allowed = self._parser.can_fetch(self.settings.user_agent, url)
            except Exception as exc:  # noqa: BLE001
                return FetchDecision(False, f"robots_parse_error:{exc}", url)
            if not allowed:
                return FetchDecision(False, "robots_txt_disallow", url)

        return FetchDecision(True, "allowed", url)

    def last_robots_error(self) -> str | None:
        return self._robots_error


def terms_reminder() -> str:
    return (
        "Live fetch is opt-in. Re-check robots.txt and the current terms before enabling "
        f"ALLOW_LIVE_FETCH. robots.txt={ROBOTS_URL} terms={TERMS_URL}"
    )


def write_skip_note(path: Path, url: str, reason: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = f"{datetime.now(timezone.utc).isoformat()}\t{url}\t{reason}\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)
