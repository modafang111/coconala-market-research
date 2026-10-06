from pathlib import Path
from unittest.mock import patch

import pytest

from config import Settings
from src.mailer import build_email_body, send_mail
from src.notify import (
    MailNotConfiguredError,
    can_send_notification,
    notify_job,
    notify_mail,
    send_notification,
)


def test_notify_job_uses_shared_helper():
    with patch("src.notify.notify_mail.notify_job", return_value=True) as mocked:
        assert notify_job("start", log_path="x.log") is True
    mocked.assert_called_once_with(
        "coconala-market-research",
        "start",
        note="",
        crash="",
        details=None,
        log_path="x.log",
        subject="",
        counts=None,
    )


def test_notify_job_accepts_custom_subject():
    sent: list[tuple[str, str]] = []
    settings = notify_mail.NotifySettings(
        to_email="to@example.com",
        smtp_user="from@example.com",
        smtp_password="test",
    )
    result = notify_mail.notify_job(
        "coconala-market-research",
        "end",
        subject="[ココナラ市場調査] テスト",
        settings=settings,
        sender=lambda _settings, subject, body: (
            sent.append((subject, body)) is None,
            "",
        ),
    )
    assert result is True
    assert sent[0][0] == "[ココナラ市場調査] テスト"


def test_send_notification_uses_notify_note():
    with (
        patch("src.notify.can_send_notification", return_value=True),
        patch("src.notify.notify_note", return_value=True) as mocked,
    ):
        send_notification(subject="hello", body="world")
    mocked.assert_called_once_with("hello", "world")


def test_send_notification_raises_when_not_configured():
    with patch("src.notify.can_send_notification", return_value=False):
        with pytest.raises(MailNotConfiguredError):
            send_notification(subject="s", body="b")


def test_can_send_notification_uses_home_settings():
    class Ready:
        def ready(self) -> bool:
            return True

    with patch("src.notify.notify_mail.home_settings", return_value=Ready()):
        assert can_send_notification() is True


def test_send_mail_skips_when_disabled(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("src.notify.can_send_notification", lambda **_kwargs: False)
    settings = Settings(mail_to="a@b.c")
    settings.reports_dir = tmp_path
    assert send_mail(settings, "s", "b") is False


def test_send_mail_calls_notify(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("src.notify.can_send_notification", lambda **_kwargs: True)
    settings = Settings()
    with patch("src.mailer.send_notification") as mocked:
        assert send_mail(settings, "subj", "body") is True
        mocked.assert_called_once_with(subject="subj", body="body")


def test_build_email_body_includes_counts(tmp_path: Path):
    body = build_email_body(
        {
            "fetched_at": "2026-08-30T09:00:00+00:00",
            "fetched_count": 12,
            "new_product_count": 12,
            "previous_snapshot_count": 0,
            "review_increased": [],
            "price_changed": [],
            "search_rank_improved": [],
            "ranking_changed": [],
            "top_scored": [{"title": "A", "score": 10, "product_url": "https://coconala.com/services/1"}],
            "category_counts": [("Web", 3)],
            "notable_keywords": [("WordPress", 4)],
        },
        csv_path=tmp_path / "a.csv",
        html_path=tmp_path / "a.html",
        db_path=tmp_path / "a.sqlite3",
        source="live",
        skip_count=2,
    )
    assert "取得件数: 12" in body
    assert "スキップ件数: 2" in body
    assert "WordPress" in body
