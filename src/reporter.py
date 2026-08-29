"""CSV export and HTML report generation."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape

from config import PROJECT_ROOT, Settings
from src.utils import now_stamp, relative_to_project

logger = logging.getLogger(__name__)

TEMPLATE_DIR = PROJECT_ROOT / "src" / "templates"


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )


def export_csv(rows: list[dict[str, Any]], settings: Settings, stamp: str | None = None) -> Path:
    settings.data_processed_dir.mkdir(parents=True, exist_ok=True)
    stamp = stamp or now_stamp()
    path = settings.data_processed_dir / f"products_{stamp}.csv"
    columns = [
        "product_url",
        "title",
        "seller_name",
        "seller_url",
        "category",
        "sub_category",
        "price",
        "rating",
        "review_count",
        "favorite_count",
        "sales_count",
        "ranking_position",
        "description_excerpt",
        "image_url",
        "keyword",
        "search_rank",
        "page_number",
        "score",
        "price_band",
        "is_new",
        "review_delta",
        "price_delta",
        "search_rank_delta",
        "ranking_position_delta",
        "fetched_at",
        "first_seen_at",
        "last_seen_at",
    ]
    frame = pd.DataFrame(rows)
    for column in columns:
        if column not in frame.columns:
            frame[column] = None
    ordered = frame[columns]
    ordered.to_csv(path, index=False, encoding="utf-8-sig")
    logger.info("Wrote CSV %s (%s rows)", path, len(ordered))
    return path


def write_html_report(
    analysis: dict[str, Any],
    settings: Settings,
    *,
    csv_path: Path,
    db_path: Path,
    log_path: Path,
    stamp: str | None = None,
    source: str = "sample",
    skip_count: int = 0,
) -> Path:
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    stamp = stamp or now_stamp()
    path = settings.reports_dir / f"report_{stamp}.html"
    template = _env().get_template("report.html.j2")
    html = template.render(
        analysis=analysis,
        csv_path=str(csv_path),
        db_path=str(db_path),
        log_path=str(log_path),
        source=source,
        skip_count=skip_count,
        interval=settings.request_interval_seconds,
        max_pages=settings.max_pages_per_keyword,
        max_items=settings.max_items_per_run,
        live_fetch=settings.allow_live_fetch,
    )
    path.write_text(html, encoding="utf-8")
    logger.info("Wrote HTML report %s", path)
    return path


def format_path(path: Path) -> str:
    return relative_to_project(path)
