"""line-stamp-auto と同じ共通通知（cloud-agent-sync の notify_job）。

パスワードは D:\\dev\\cloud-agent-sync\\notify.local.json だけを使う。
このプロジェクトの .env には SMTP を置かない。
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any, Sequence

logger = logging.getLogger(__name__)

PROJECT = "coconala-market-research"
CLOUD_AGENT_SYNC = Path(
    os.environ.get("CLOUD_AGENT_SYNC_DIR", r"D:\dev\cloud-agent-sync")
)

if str(CLOUD_AGENT_SYNC) not in sys.path:
    sys.path.insert(0, str(CLOUD_AGENT_SYNC))

import notify as notify_mail

__all__ = [
    "MailNotConfiguredError",
    "PROJECT",
    "can_send_notification",
    "notify_job",
    "notify_note",
    "notify_mail",
    "send_notification",
]


class MailNotConfiguredError(ValueError):
    """cloud-agent-sync の notify.local.json が未設定。"""


def can_send_notification(**_kwargs: Any) -> bool:
    try:
        return bool(notify_mail.home_settings().ready())
    except Exception:  # noqa: BLE001
        return False


def notify_job(
    event: str,
    *,
    note: str = "",
    crash: str = "",
    details: Sequence[str] | None = None,
    log_path: Path | str | None = None,
    subject: str = "",
    counts: Any = None,
) -> bool:
    """開始・終了・障害。設定は cloud-agent-sync 側だけを見る。"""
    try:
        ok = bool(
            notify_mail.notify_job(
                PROJECT,
                event,
                note=note,
                crash=crash,
                details=details,
                log_path=log_path,
                subject=subject,
                counts=counts,
            )
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("cloud-agent-sync通知失敗: %s", exc)
        return False
    if not ok:
        logger.warning("cloud-agent-sync通知は送信されませんでした: event=%s", event)
    return ok


def notify_note(subject: str, body: str) -> bool:
    """調査結果など、件名・本文をそのまま送る。"""
    try:
        ok = bool(notify_mail.notify_note(PROJECT, subject, body))
    except Exception as exc:  # noqa: BLE001
        logger.warning("cloud-agent-sync通知失敗: %s", exc)
        return False
    if not ok:
        logger.warning("cloud-agent-sync通知は送信されませんでした: %s", subject)
    return ok


def send_notification(*, subject: str, body: str, **_kwargs: Any) -> None:
    """1通送る。未設定または失敗なら例外。"""
    if not can_send_notification():
        raise MailNotConfiguredError(
            "共通通知が使えません。"
            f" {CLOUD_AGENT_SYNC / 'notify.local.json'} を確認してください。"
            " line-stamp-auto と同じ設定です。"
        )
    if not notify_note(subject, body):
        raise RuntimeError(f"共通通知の送信に失敗しました: {subject}")
