"""Shared helpers: logging, numbers, URLs, timestamps."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse, urlunparse

from config import PROJECT_ROOT, Settings

JST_OFFSET_HOURS = 9


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return now_utc().replace(microsecond=0).isoformat()


def now_stamp() -> str:
    return now_utc().strftime("%Y%m%d_%H%M%S")


def setup_logging(settings: Settings, run_stamp: str | None = None) -> Path:
    settings.ensure_directories()
    stamp = run_stamp or now_stamp()
    log_path = settings.logs_dir / f"run_{stamp}.log"
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    root.addHandler(file_handler)
    root.addHandler(stream_handler)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    return log_path


SQLITE_MAX_INT = (2**63) - 1
MAX_INT_DIGITS = 12


def parse_int(value: Any, *, max_digits: int = MAX_INT_DIGITS) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        if value > SQLITE_MAX_INT or value < 0:
            return None
        return value
    if isinstance(value, float):
        value = int(value)
        if value > SQLITE_MAX_INT or value < 0:
            return None
        return value
    text = str(value).strip()
    if not text:
        return None
    if len(text) > 40:
        match = re.search(r"(\d{1,3}(?:,\d{3})+|\d{1,12})", text)
        if not match:
            return None
        text = match.group(1)
    digits = re.sub(r"[^\d]", "", text)
    if not digits or len(digits) > max_digits:
        return None
    try:
        number = int(digits)
    except ValueError:
        return None
    if number > SQLITE_MAX_INT:
        return None
    return number


def parse_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text = str(value).strip().replace(",", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def parse_price_jpy(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    text = str(value)
    match = re.search(r"(\d{1,3}(?:,\d{3})+|\d{1,9})\s*円", text)
    if match:
        return parse_int(match.group(1))
    if len(text) > 40:
        return None
    return parse_int(text)


def none_to_zero(value: int | float | None) -> float:
    return 0.0 if value is None else float(value)


def normalize_url(url: str | None, base: str = "https://coconala.com") -> str | None:
    if not url:
        return None
    text = url.strip().replace("&amp;", "&")
    if not text or text.startswith("#") or text.lower().startswith("javascript:"):
        return None
    absolute = urljoin(base, text)
    parsed = urlparse(absolute)
    if parsed.scheme not in {"http", "https"}:
        return None
    cleaned = parsed._replace(fragment="")
    return urlunparse(cleaned)


def clip_text(value: str | None, limit: int = 240) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", value).strip()
    if not text:
        return None
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def split_keywords(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[,、\n]+", raw)
    seen: set[str] = set()
    result: list[str] = []
    for part in parts:
        keyword = part.strip()
        if not keyword or keyword in seen:
            continue
        seen.add(keyword)
        result.append(keyword)
    return result


def relative_to_project(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)
