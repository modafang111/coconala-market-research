"""Load settings from environment variables and optional CLI overrides."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent

DEFAULT_KEYWORDS: tuple[str, ...] = ("wordpress",)

MIN_REQUEST_INTERVAL_SECONDS = 5.0
DEFAULT_MAIL_TO = "modafang111@gmail.com"
BASE_URL = "https://coconala.com"


def _load_env() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value.strip())
    except ValueError:
        return default


def _split_keywords(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    seen: set[str] = set()
    result: list[str] = []
    for part in raw.replace("、", ",").split(","):
        keyword = part.strip()
        if not keyword or keyword in seen:
            continue
        seen.add(keyword)
        result.append(keyword)
    return result


def _as_float(value: str | None, default: float) -> float:
    if value is None or value.strip() == "":
        return default
    try:
        return float(value.strip())
    except ValueError:
        return default


@dataclass
class Settings:
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = ""
    mail_to: str = DEFAULT_MAIL_TO
    run_mode: str = "once"
    allow_live_fetch: bool = False
    fetch_product_details: bool = False
    html_backend: str = "requests"
    request_interval_seconds: float = MIN_REQUEST_INTERVAL_SECONDS
    max_pages_per_keyword: int = 3
    max_items_per_run: int = 40
    daily_run_at: str = "02:00"
    request_timeout_seconds: int = 20
    user_agent: str = (
        "CoconalaMarketResearch/1.0 "
        "(local market research; +https://github.com/modafang111/coconala-market-research)"
    )
    save_raw_html: bool = False
    keywords: list[str] = field(default_factory=lambda: list(DEFAULT_KEYWORDS))
    sqlite_path: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "processed" / "coconala.sqlite3")
    data_raw_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "raw")
    data_processed_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "processed")
    reports_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "reports")
    logs_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "logs")
    fixtures_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "fixtures")

    def validate(self) -> None:
        if self.request_interval_seconds < MIN_REQUEST_INTERVAL_SECONDS:
            self.request_interval_seconds = MIN_REQUEST_INTERVAL_SECONDS
        if self.max_pages_per_keyword < 1:
            self.max_pages_per_keyword = 1
        if self.max_items_per_run < 1:
            self.max_items_per_run = 1
        backend = self.html_backend.strip().lower()
        if backend not in {"requests", "playwright"}:
            self.html_backend = "requests"
        else:
            self.html_backend = backend
        mode = self.run_mode.strip().lower()
        if mode not in {"once", "daily", "sample"}:
            self.run_mode = "once"
        else:
            self.run_mode = mode
        if not self.mail_from and self.smtp_user:
            self.mail_from = self.smtp_user
        if not self.mail_to:
            self.mail_to = DEFAULT_MAIL_TO

    def ensure_directories(self) -> None:
        for path in (
            self.data_raw_dir,
            self.data_processed_dir,
            self.reports_dir,
            self.logs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

    @property
    def mail_enabled(self) -> bool:
        from src.notify import can_send_notification

        return can_send_notification()


def load_settings() -> Settings:
    _load_env()
    settings = Settings(
        smtp_host=os.getenv("SMTP_HOST", "").strip(),
        smtp_port=_as_int(os.getenv("SMTP_PORT"), 587),
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        mail_from=os.getenv("MAIL_FROM", "").strip(),
        mail_to=os.getenv("MAIL_TO", DEFAULT_MAIL_TO).strip() or DEFAULT_MAIL_TO,
        run_mode=os.getenv("RUN_MODE", "once"),
        allow_live_fetch=_as_bool(os.getenv("ALLOW_LIVE_FETCH"), False),
        fetch_product_details=_as_bool(os.getenv("FETCH_PRODUCT_DETAILS"), False),
        html_backend=os.getenv("HTML_BACKEND", "requests"),
        request_interval_seconds=_as_float(
            os.getenv("REQUEST_INTERVAL_SECONDS"), MIN_REQUEST_INTERVAL_SECONDS
        ),
        max_pages_per_keyword=_as_int(os.getenv("MAX_PAGES_PER_KEYWORD"), 3),
        max_items_per_run=_as_int(os.getenv("MAX_ITEMS_PER_RUN"), 40),
        daily_run_at=os.getenv("DAILY_RUN_AT", "02:00").strip() or "02:00",
        request_timeout_seconds=_as_int(os.getenv("REQUEST_TIMEOUT_SECONDS"), 20),
        user_agent=os.getenv(
            "USER_AGENT",
            "CoconalaMarketResearch/1.0 "
            "(local market research; +https://github.com/modafang111/coconala-market-research)",
        ).strip(),
        save_raw_html=_as_bool(os.getenv("SAVE_RAW_HTML"), False),
        keywords=_split_keywords(os.getenv("KEYWORDS")) or list(DEFAULT_KEYWORDS),
    )
    settings.validate()
    return settings
