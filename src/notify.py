"""Shared notification helper.

Prefers a local common notify function already set up on the PC
(no Gmail app password). SMTP is only a fallback.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import logging
import os
import smtplib
import ssl
import sys
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]

_COMMON_NAMES = (
    "send_email",
    "SendEmail",
    "send_notification",
    "send_notify_mail",
    "send_notify",
    "send_mail",
    "notify",
    "notify_email",
)


class MailNotConfiguredError(ValueError):
    """No common notify helper and SMTP is incomplete."""


def _common_candidate_files() -> list[Path]:
    raw = os.getenv("COMMON_NOTIFY_PATH", "").strip().strip('"')
    paths: list[Path] = []
    if raw:
        paths.append(Path(raw))
    extra_dir = os.getenv("COMMON_NOTIFY_DIR", "").strip().strip('"')
    explicit = [
        Path(extra_dir) / "email_sender.py" if extra_dir else None,
        Path(r"D:\Dev\lib\email_sender.py"),
        Path(r"D:\Dev\lib\LibSendEmail.py"),
        Path(r"D:\Dev\cloud-agent-sync\notify.py"),
        Path(r"D:\Dev\imgstock_auto\src\notifier.py"),
        Path(r"D:\Dev\line_stamp_analyzer\src\line_stamp_analyzer\utils\mailer.py"),
    ]
    for path in explicit:
        if path is not None:
            paths.append(path)
    names = (
        "notify.py",
        "mail.py",
        "mail_notify.py",
        "send_mail.py",
        "notification.py",
        "email_sender.py",
        "notifier.py",
    )
    roots = [
        Path(extra_dir) if extra_dir else None,
        Path(r"D:\Dev\common"),
        Path(r"D:\Dev\shared"),
        Path(r"D:\Dev\lib"),
        Path(r"C:\Dev\common"),
        Path.home() / "Dev" / "common",
        Path(r"D:\Dev\line-stamp-auto"),
        Path(r"D:\Dev\line-stanmp-auto"),
        Path(r"D:\Dev\line_stamp_auto"),
        Path(r"C:\Dev\line-stamp-auto"),
        Path(r"D:\Dev\line-stamp-auto\src"),
        Path(r"D:\Dev\line-stamp-auto\lib"),
        Path(r"D:\Dev\line-stamp-auto\utils"),
        Path(r"D:\Dev\line-stamp-auto\common"),
        Path(r"D:\Dev\line-stamp-auto\scripts"),
    ]
    for root in roots:
        if root is None:
            continue
        for name in names:
            paths.append(root / name)
    # unique, keep order
    seen: set[str] = set()
    out: list[Path] = []
    for path in paths:
        key = str(path).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(path)
    return out


def find_common_notify_file() -> Path | None:
    for path in _common_candidate_files():
        if path.is_file():
            return path
    return None


def _config_defines_smtp_server(folder: Path) -> bool:
    cfg = folder / "config.py"
    if not cfg.is_file():
        return False
    try:
        text = cfg.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False
    return "smtp_server" in text


def _dirs_for_helper_imports(helper_path: Path) -> list[str]:
    helper_dir = helper_path.resolve().parent
    dev_root = helper_dir.parent
    candidates = [
        helper_dir,
        helper_dir / "src",
        dev_root / "line-stamp-auto" / "src",
        dev_root / "line-stamp-auto",
        Path(r"D:\Dev\line-stamp-auto\src"),
        Path(r"D:\Dev\line-stamp-auto"),
        helper_dir.parent,
        Path(r"D:\Dev\lib"),
        Path(r"D:\Dev\common"),
    ]
    with_smtp: list[Path] = []
    with_config: list[Path] = []
    helper_only: list[Path] = []
    seen: set[str] = set()
    for folder in candidates:
        try:
            resolved = folder.resolve()
        except OSError:
            continue
        key = str(resolved).lower()
        if key in seen or not resolved.is_dir():
            continue
        seen.add(key)
        if _config_defines_smtp_server(resolved):
            with_smtp.append(resolved)
        elif (resolved / "config.py").is_file():
            with_config.append(resolved)
        elif resolved == helper_dir:
            helper_only.append(resolved)
    ordered = [*with_smtp, *with_config, *helper_only]
    if ordered:
        logger.info("Helper import dirs: %s", " | ".join(str(p) for p in ordered))
    return [str(p) for p in ordered]


def _load_module(path: Path) -> Any:
    """Load a helper without letting this project's config.py shadow D:\\Dev\\lib\\config.py."""
    mod_name = "coconala_common_notify_" + hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:12]
    saved_path = list(sys.path)
    saved_config = {
        name: sys.modules[name]
        for name in list(sys.modules)
        if name == "config" or name.startswith("config.")
    }
    for name in saved_config:
        del sys.modules[name]
    project_root = PROJECT_ROOT.resolve()
    filtered = []
    for entry in saved_path:
        try:
            if Path(entry).resolve() == project_root:
                continue
        except OSError:
            pass
        filtered.append(entry)
    sys.path[:] = [*_dirs_for_helper_imports(path), *filtered]
    try:
        spec = importlib.util.spec_from_file_location(mod_name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Cannot load {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path[:] = saved_path
        for name in list(sys.modules):
            if (name == "config" or name.startswith("config.")) and name not in saved_config:
                sys.modules.pop(name, None)
        sys.modules.update(saved_config)


def _callable_from_module(module: Any) -> Callable[..., Any] | None:
    for name in _COMMON_NAMES:
        fn = getattr(module, name, None)
        if callable(fn):
            return fn
    return None


def find_common_notify_callable() -> Callable[..., Any] | None:
    path = find_common_notify_file()
    if path is None:
        return None
    try:
        module = _load_module(path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Common notify file found but failed to load %s: %s", path, exc)
        return None
    fn = _callable_from_module(module)
    if fn is None:
        logger.warning("No notify function in %s (tried %s)", path, ", ".join(_COMMON_NAMES))
        return None
    logger.info("Using common notify helper %s:%s", path, fn.__name__)
    return fn


def _call_common(fn: Callable[..., Any], *, subject: str, body: str, mail_to: str) -> None:
    sig = inspect.signature(fn)
    names = set(sig.parameters)
    kwargs: dict[str, Any] = {}
    if "subject" in names:
        kwargs["subject"] = subject
    if "body" in names:
        kwargs["body"] = body
    if "text" in names and "body" not in names:
        kwargs["text"] = body
    if "to" in names:
        kwargs["to"] = mail_to
    if "mail_to" in names:
        kwargs["mail_to"] = mail_to
    if "recipient" in names:
        kwargs["recipient"] = mail_to
    if "to_addr" in names:
        kwargs["to_addr"] = mail_to
    if "to_email" in names:
        kwargs["to_email"] = mail_to
    if kwargs:
        fn(**kwargs)
        return
    params = [p for p in sig.parameters.values() if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
    if len(params) >= 3:
        fn(mail_to, subject, body)
        return
    if len(params) == 2:
        fn(subject, body)
        return
    raise TypeError(f"Cannot call {fn!r} with subject/body")


def is_mail_configured(
    *,
    smtp_host: str,
    mail_from: str,
    mail_to: str,
    smtp_user: str = "",
    smtp_password: str = "",
) -> bool:
    if not (smtp_host.strip() and mail_from.strip() and mail_to.strip()):
        return False
    if smtp_user.strip() and not smtp_password:
        return False
    return True


def can_send_notification(
    *,
    mail_to: str = "",
    smtp_host: str = "",
    mail_from: str = "",
    smtp_user: str = "",
    smtp_password: str = "",
) -> bool:
    if find_common_notify_callable() is not None:
        return True
    return is_mail_configured(
        smtp_host=smtp_host,
        mail_from=mail_from or mail_to,
        mail_to=mail_to,
        smtp_user=smtp_user,
        smtp_password=smtp_password,
    )


def _send_via_smtp(
    *,
    smtp_host: str,
    smtp_port: int,
    mail_from: str,
    mail_to: str,
    subject: str,
    body: str,
    smtp_user: str,
    smtp_password: str,
    timeout: int,
) -> None:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = mail_from
    message["To"] = mail_to
    message.set_content(body)
    port = int(smtp_port)
    user = smtp_user.strip()
    if port == 465:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(smtp_host, port, context=context, timeout=timeout) as smtp:
            if user:
                smtp.login(user, smtp_password)
            smtp.send_message(message)
        return
    with smtplib.SMTP(smtp_host, port, timeout=timeout) as smtp:
        smtp.ehlo()
        try:
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        except smtplib.SMTPException:
            logger.info("STARTTLS was not available; sending without TLS.")
        if user:
            smtp.login(user, smtp_password)
        smtp.send_message(message)


def send_notification(
    *,
    subject: str,
    body: str,
    mail_to: str = "",
    smtp_host: str = "",
    smtp_port: int = 587,
    mail_from: str = "",
    smtp_user: str = "",
    smtp_password: str = "",
    timeout: int = 30,
) -> None:
    """Send one UTF-8 text mail via common helper, else SMTP."""
    recipient = mail_to.strip()
    common = find_common_notify_callable()
    if common is not None:
        _call_common(common, subject=subject, body=body, mail_to=recipient)
        return

    host = smtp_host.strip()
    sender = mail_from.strip()
    user = smtp_user.strip()
    if not is_mail_configured(
        smtp_host=host,
        mail_from=sender,
        mail_to=recipient,
        smtp_user=user,
        smtp_password=smtp_password,
    ):
        looked = ", ".join(str(p) for p in _common_candidate_files()[:8])
        raise MailNotConfiguredError(
            "No common notify helper and SMTP is not configured. "
            f"Looked for helper at: {looked}. "
            "Set COMMON_NOTIFY_PATH to the existing notify .py, or SMTP_* in .env."
        )
    _send_via_smtp(
        smtp_host=host,
        smtp_port=smtp_port,
        mail_from=sender,
        mail_to=recipient,
        subject=subject,
        body=body,
        smtp_user=user,
        smtp_password=smtp_password,
        timeout=timeout,
    )
