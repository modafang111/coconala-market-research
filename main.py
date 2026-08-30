"""CLI entry point for one-shot, daily, or sample research runs."""

from __future__ import annotations

import argparse
import logging
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import Settings, load_settings
from src.analyzer import analyze
from src.compliance import ComplianceGuard, terms_reminder
from src.crawler import Crawler
from src.database import Database
from src.mailer import build_email_body, send_mail, write_preview
from src.notify import notify_job
from src.reporter import export_csv, write_html_report
from src.utils import now_iso, now_stamp, setup_logging, split_keywords

logger = logging.getLogger(__name__)


def _configure_stdio() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ココナラ公開ページの市場調査MVP（ログイン不要の範囲のみ）"
    )
    parser.add_argument(
        "--mode",
        choices=["once", "daily", "sample"],
        help="once=1回実行 / daily=プロセス内定期実行 / sample=同梱HTMLのみ",
    )
    parser.add_argument("--keywords", help="カンマ区切りキーワード")
    parser.add_argument("--max-pages", type=int, help="キーワードあたりの最大ページ数")
    parser.add_argument("--max-items", type=int, help="1回の実行で保存する最大商品数")
    parser.add_argument("--live", action="store_true", help="公開ページへのHTTP取得を有効化（要確認）")
    parser.add_argument("--no-live", action="store_true", help="ライブ取得をしない")
    parser.add_argument("--fetch-details", action="store_true", help="商品詳細ページも取得")
    parser.add_argument(
        "--send-test-mail",
        action="store_true",
        help="調査はせず、通知メールのテスト送信だけ行う",
    )
    return parser.parse_args(argv)


def apply_args(settings: Settings, args: argparse.Namespace) -> Settings:
    if args.mode:
        settings.run_mode = args.mode
    if args.keywords:
        keywords = split_keywords(args.keywords)
        if keywords:
            settings.keywords = keywords
    if args.max_pages is not None:
        settings.max_pages_per_keyword = args.max_pages
    if args.max_items is not None:
        settings.max_items_per_run = args.max_items
    if args.live:
        settings.allow_live_fetch = True
    if args.no_live or settings.run_mode == "sample":
        settings.allow_live_fetch = False
    if args.fetch_details:
        settings.fetch_product_details = True
    settings.validate()
    return settings


def run_once(settings: Settings) -> int:
    stamp = now_stamp()
    log_path = setup_logging(settings, stamp)
    notify_job("start", log_path=log_path)
    logger.info("Start run stamp=%s mode=%s live=%s", stamp, settings.run_mode, settings.allow_live_fetch)
    logger.info(terms_reminder())

    db = Database(settings.sqlite_path)
    started_at = now_iso()
    run_id = db.start_run(started_at)
    crawler = Crawler(settings, ComplianceGuard(settings))
    error_message = None
    status = "success"
    fetched_count = 0
    new_count = 0
    updated_count = 0

    try:
        crawl = crawler.collect()
        fetched_at = now_iso()
        for url, reason in crawl.skips:
            db.add_skip(url, reason, fetched_at)
        for item in crawl.items:
            try:
                _, is_new = db.upsert_item(item, fetched_at)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Skip save %s (%s)", item.product_url, exc)
                db.add_skip(item.product_url, f"save_error:{exc}", fetched_at)
                continue
            fetched_count += 1
            if is_new:
                new_count += 1
            else:
                updated_count += 1

        previous = db.latest_snapshots_before(fetched_at)
        current_rows = db.snapshots_at(fetched_at)
        analysis = analyze(current_rows, previous, fetched_at=fetched_at)
        csv_path = export_csv(analysis["items"], settings, stamp)
        html_path = write_html_report(
            analysis,
            settings,
            csv_path=csv_path,
            db_path=settings.sqlite_path,
            log_path=log_path,
            stamp=stamp,
            source=crawl.source,
            skip_count=len(crawl.skips),
        )
        body = build_email_body(
            analysis,
            csv_path=csv_path,
            html_path=html_path,
            db_path=settings.sqlite_path,
            source=crawl.source,
            skip_count=len(crawl.skips),
            error_message="; ".join(crawl.errors) if crawl.errors else None,
        )
        preview_path = settings.reports_dir / f"last_notification_{stamp}.txt"
        write_preview(body, preview_path)
        sent = send_mail(
            settings,
            subject=f"[ココナラ市場調査] {fetched_at} 取得{fetched_count}件 新規{new_count}件",
            body=body,
        )
        if crawl.errors:
            status = "partial"
            error_message = "; ".join(crawl.errors)
        if not crawl.items and crawl.source == "live":
            status = "partial"
            error_message = (error_message + "; " if error_message else "") + "no_items_fetched"
        logger.info(
            "Finished status=%s fetched=%s new=%s updated=%s mail_sent=%s csv=%s html=%s",
            status,
            fetched_count,
            new_count,
            updated_count,
            sent,
            csv_path,
            html_path,
        )
        db.finish_run(
            run_id,
            status=status,
            fetched_count=fetched_count,
            new_product_count=new_count,
            updated_product_count=updated_count,
            error_message=error_message,
        )
        return 0 if status == "success" else 1
    except Exception as exc:  # noqa: BLE001
        logger.exception("Run failed: %s", exc)
        notify_job("end", crash=traceback.format_exc(), log_path=log_path)
        db.finish_run(
            run_id,
            status="error",
            fetched_count=fetched_count,
            new_product_count=new_count,
            updated_product_count=updated_count,
            error_message=str(exc),
        )
        return 1
    finally:
        crawler.close()


def run_daily(settings: Settings) -> int:
    import schedule

    logger_boot = logging.getLogger("daily")
    settings.ensure_directories()
    setup_logging(settings, now_stamp())
    logger_boot.info("Daily scheduler started. Next job at %s", settings.daily_run_at)

    def job() -> None:
        cycle = load_settings()
        cycle.run_mode = "once"
        run_once(cycle)

    schedule.every().day.at(settings.daily_run_at).do(job)
    logger_boot.info("Running an initial cycle now, then waiting for %s", settings.daily_run_at)
    job()
    while True:
        schedule.run_pending()
        time.sleep(30)


def send_test_mail(settings: Settings) -> int:
    settings.ensure_directories()
    stamp = now_stamp()
    setup_logging(settings, stamp)
    body = (
        "ココナラ市場調査ツール テスト通知\n"
        "\n"
        "このメールは --send-test-mail の確認用です。\n"
        "本文が届けば、日次実行の通知も line-stamp-auto と同じ共通通知で送れます。\n"
        f"共通通知: D:\\dev\\cloud-agent-sync\\notify.py\n"
    )
    preview_path = settings.reports_dir / f"last_notification_{stamp}.txt"
    write_preview(body, preview_path)
    if not settings.mail_enabled:
        logger.error(
            "共通通知が使えません。"
            " D:\\dev\\cloud-agent-sync\\notify.local.json を確認してください。"
            " line-stamp-auto と同じ設定です。このプロジェクトの .env には SMTP を書きません。"
        )
        logger.info("Preview: %s", preview_path)
        return 1
    sent = send_mail(settings, subject="[ココナラ市場調査] テスト通知", body=body)
    if sent:
        logger.info("テスト通知を送信しました")
        return 0
    logger.error("Test mail was not sent. See the log above.")
    return 1


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = parse_args(argv)
    settings = apply_args(load_settings(), args)
    if args.send_test_mail:
        return send_test_mail(settings)
    if settings.run_mode == "daily":
        return run_daily(settings)
    return run_once(settings)


if __name__ == "__main__":
    sys.exit(main())
