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


def test_send_notification_uses_common_helper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    out = tmp_path / "sent.txt"
    helper = tmp_path / "notify.py"
    helper.write_text(
        "def send_notification(subject, body, to=None):\n"
        f"    open(r'{out}', 'w', encoding='utf-8').write(subject + '\\n' + body + '\\n' + (to or ''))\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COMMON_NOTIFY_PATH", str(helper))
    send_notification(subject="hello", body="world", mail_to="a@b.c")
    text = out.read_text(encoding="utf-8")
    assert "hello" in text
    assert "world" in text
    assert "a@b.c" in text


def test_common_helper_uses_its_own_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    lib = tmp_path / "lib"
    lib.mkdir()
    out = tmp_path / "sent.txt"
    (lib / "config.py").write_text("smtp_server = 'from-lib'\n", encoding="utf-8")
    (lib / "email_sender.py").write_text(
        "from config import smtp_server\n"
        "def send_email(subject, body):\n"
        f"    open(r'{out}', 'w', encoding='utf-8').write(smtp_server)\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COMMON_NOTIFY_PATH", str(lib / "email_sender.py"))
    send_notification(subject="s", body="b", mail_to="a@b.c")
    assert out.read_text(encoding="utf-8") == "from-lib"
    import config as project_config

    assert not hasattr(project_config, "smtp_server")


def test_common_helper_config_in_parent_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    lib = tmp_path / "lib"
    lib.mkdir()
    out = tmp_path / "sent.txt"
    (tmp_path / "config.py").write_text("smtp_server = 'from-parent'\n", encoding="utf-8")
    (lib / "email_sender.py").write_text(
        "from config import smtp_server\n"
        "def send_email(subject, body):\n"
        f"    open(r'{out}', 'w', encoding='utf-8').write(smtp_server)\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COMMON_NOTIFY_PATH", str(lib / "email_sender.py"))
    send_notification(subject="s", body="b", mail_to="a@b.c")
    assert out.read_text(encoding="utf-8") == "from-parent"


def test_common_helper_config_from_line_stamp_auto_src(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    lib = tmp_path / "lib"
    src = tmp_path / "line-stamp-auto" / "src"
    lib.mkdir()
    src.mkdir(parents=True)
    out = tmp_path / "sent.txt"
    (src / "config.py").write_text("smtp_server = 'from-stamp'\n", encoding="utf-8")
    (lib / "email_sender.py").write_text(
        "from config import smtp_server\n"
        "def send_email(subject, body):\n"
        f"    open(r'{out}', 'w', encoding='utf-8').write(smtp_server)\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("COMMON_NOTIFY_PATH", str(lib / "email_sender.py"))
    send_notification(subject="s", body="b", mail_to="a@b.c")
    assert out.read_text(encoding="utf-8") == "from-stamp"


def test_send_notification_raises_when_not_configured(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("COMMON_NOTIFY_PATH", raising=False)
    monkeypatch.setattr("src.notify.find_common_notify_callable", lambda: None)
    monkeypatch.setattr("src.notify.find_common_notify_file", lambda: None)
    with pytest.raises(MailNotConfiguredError):
        send_notification(
            smtp_host="",
            smtp_port=587,
            mail_from="a@b.c",
            mail_to="a@b.c",
            subject="s",
            body="b",
        )


def test_send_notification_uses_starttls_login(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("src.notify.find_common_notify_callable", lambda: None)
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
