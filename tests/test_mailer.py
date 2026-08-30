from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from config import Settings
from src.mailer import build_email_body, send_mail
from src.notify import MailNotConfiguredError, is_mail_configured, send_notification


def test_is_mail_configured_requires_host_from_to():
    assert not is_mail_configured(smtp_host="", mail_from="a@b.c", mail_to="a@b.c")
    assert is_mail_configured(smtp_host="smtp.gmail.com", mail_from="a@b.c", mail_to="a@b.c")


def test_is_mail_configured_requires_password_when_user_set():
    assert not is_mail_configured(
        smtp_host="smtp.gmail.com",
        mail_from="a@b.c",
        mail_to="a@b.c",
        smtp_user="a@b.c",
        smtp_password="",
    )
    assert is_mail_configured(
        smtp_host="smtp.gmail.com",
        mail_from="a@b.c",
        mail_to="a@b.c",
        smtp_user="a@b.c",
        smtp_password="app-pass",
    )


def test_send_notification_raises_when_not_configured():
    with pytest.raises(MailNotConfiguredError):
        send_notification(
            smtp_host="",
            smtp_port=587,
            mail_from="a@b.c",
            mail_to="a@b.c",
            subject="s",
            body="b",
        )


def test_send_notification_uses_starttls_login():
    smtp = MagicMock()
    with patch("src.notify.smtplib.SMTP", return_value=smtp) as ctor:
        smtp.__enter__.return_value = smtp
        send_notification(
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            smtp_user="a@b.c",
            smtp_password="secret",
            mail_from="a@b.c",
            mail_to="a@b.c",
            subject="hello",
            body="world",
        )
    ctor.assert_called_once()
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with("a@b.c", "secret")
    smtp.send_message.assert_called_once()


def test_send_mail_skips_when_disabled(tmp_path: Path):
    settings = Settings(smtp_host="", mail_from="", mail_to="a@b.c")
    settings.reports_dir = tmp_path
    assert send_mail(settings, "s", "b") is False


def test_send_mail_calls_notify():
    settings = Settings(
        smtp_host="smtp.example.com",
        smtp_port=587,
        smtp_user="user",
        smtp_password="pass",
        mail_from="from@example.com",
        mail_to="to@example.com",
    )
    with patch("src.mailer.send_notification") as mocked:
        assert send_mail(settings, "subj", "body") is True
        mocked.assert_called_once()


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
