from pathlib import Path
from unittest.mock import patch

from config import Settings
from main import send_test_mail


def test_send_test_mail_uses_shared_notify(tmp_path: Path, monkeypatch):
    settings = Settings()
    settings.reports_dir = tmp_path
    settings.logs_dir = tmp_path
    monkeypatch.setattr("src.notify.can_send_notification", lambda **_kwargs: True)
    with patch("main.send_mail", return_value=True) as mocked:
        assert send_test_mail(settings) == 0
    mocked.assert_called_once()
    assert mocked.call_args.kwargs["subject"] == "[ココナラ市場調査] テスト通知"


def test_send_test_mail_fails_when_not_configured(tmp_path: Path, monkeypatch):
    settings = Settings()
    settings.reports_dir = tmp_path
    settings.logs_dir = tmp_path
    monkeypatch.setattr("src.notify.can_send_notification", lambda **_kwargs: False)
    assert send_test_mail(settings) == 1
