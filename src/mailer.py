"""SMTP notification. Missing credentials skip send; a preview file is always written."""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from config import Settings
from src.utils import now_iso

logger = logging.getLogger(__name__)


def build_email_body(
    analysis: dict[str, Any],
    *,
    csv_path: Path,
    html_path: Path,
    db_path: Path,
    source: str,
    skip_count: int,
    error_message: str | None = None,
) -> str:
    lines = [
        "ココナラ市場調査ツール 実行結果",
        "",
        f"実行日時: {analysis.get('fetched_at') or now_iso()}",
        f"データソース: {source}",
        f"取得件数: {analysis.get('fetched_count', 0)}",
        f"新規検出商品数: {analysis.get('new_product_count', 0)}",
        f"前回スナップショット件数: {analysis.get('previous_snapshot_count', 0)}",
        f"スキップ件数: {skip_count}",
        "",
        "【レビュー件数が増えた商品】",
        _item_lines(analysis.get("review_increased") or [], "review_count", extra="review_delta"),
        "",
        "【価格変更があった商品】",
        _item_lines(analysis.get("price_changed") or [], "price", extra="price_delta"),
        "",
        "【検索順位が上がった商品】",
        _item_lines(analysis.get("search_rank_improved") or [], "search_rank", extra="search_rank_delta"),
        "",
        "【ランキング変動があった商品】",
        _item_lines(analysis.get("ranking_changed") or [], "ranking_position", extra="ranking_position_delta"),
        "",
        "【注目商品トップ10（売れていそうスコア）】",
        _item_lines(analysis.get("top_scored") or [], "score"),
        "",
        "【注目カテゴリ】",
        _pair_lines(analysis.get("category_counts") or []),
        "",
        "【注目キーワード】",
        _pair_lines(analysis.get("notable_keywords") or []),
        "",
        "【前回との差分】",
        f"新規: {analysis.get('new_product_count', 0)} / "
        f"レビュー増: {len(analysis.get('review_increased') or [])} / "
        f"価格変更: {len(analysis.get('price_changed') or [])} / "
        f"検索順位上昇: {len(analysis.get('search_rank_improved') or [])}",
        "",
        "【保存場所】",
        f"CSV: {csv_path}",
        f"HTML: {html_path}",
        f"SQLite: {db_path}",
    ]
    if error_message:
        lines.extend(["", "【実行時メモ】", error_message])
    return "\n".join(lines) + "\n"


def _item_lines(rows: list[dict[str, Any]], value_key: str, extra: str | None = None) -> str:
    if not rows:
        return "(該当なし)"
    lines: list[str] = []
    for index, row in enumerate(rows[:10], start=1):
        title = row.get("title") or "(無題)"
        url = row.get("product_url") or ""
        value = row.get(value_key)
        extra_text = ""
        if extra and row.get(extra) is not None:
            extra_text = f" / Δ{row.get(extra)}"
        lines.append(f"{index}. {title} ({value_key}={value}{extra_text})")
        if url:
            lines.append(f"   {url}")
    return "\n".join(lines)


def _pair_lines(pairs: list[tuple[Any, Any]]) -> str:
    if not pairs:
        return "(該当なし)"
    return "\n".join(f"- {name}: {value}" for name, value in pairs[:10])


def write_preview(body: str, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    logger.info("Wrote mail preview %s", path)
    return path


def send_mail(settings: Settings, subject: str, body: str) -> bool:
    if not settings.mail_enabled:
        logger.info("SMTP is not configured. Skipping mail send.")
        return False
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.mail_from
    message["To"] = settings.mail_to
    message.set_content(body)
    try:
        if settings.smtp_port == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(
                settings.smtp_host, settings.smtp_port, context=context, timeout=30
            ) as smtp:
                if settings.smtp_user:
                    smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
                smtp.ehlo()
                try:
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()
                except smtplib.SMTPException:
                    logger.info("STARTTLS was not available; sending without TLS.")
                if settings.smtp_user:
                    smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(message)
        logger.info("Sent notification mail to %s", settings.mail_to)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.error("Mail send failed: %s", exc)
        return False
