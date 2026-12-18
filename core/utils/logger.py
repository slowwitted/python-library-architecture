"""ماژول لاگ‌گیری استاندارد پایتون (بدون وابستگی خارجی) برای ثبت رویدادهای مهم سیستم."""

from __future__ import annotations

from functools import wraps
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])


def get_library_logger(log_path: str | Path = "logs/library.log") -> logging.Logger:
    """ایجاد یا بازگرداندن لاگر استاندارد با چرخش خودکار فایل لاگ."""
    logger = logging.getLogger("library_system")
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    handler = RotatingFileHandler(
        path,
        maxBytes=512_000,
        backupCount=3,
        encoding="utf-8",
    )
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger


def audit_action(action_name: str) -> Callable[[F], F]:
    """دکوراتور ثبت خودکار عملیات حساس (مانند تغییر قوانین یا مسدودسازی عضو) در فایل لاگ."""

    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            logger = get_library_logger()
            actor = kwargs.get("actor") or (args[1] if len(args) >= 2 else None)
            actor_name = getattr(actor, "username", "anonymous")
            try:
                result = func(*args, **kwargs)
                logger.info("ACTION=%s | ACTOR=%s | STATUS=OK", action_name, actor_name)
                return result
            except Exception as exc:
                logger.warning(
                    "ACTION=%s | ACTOR=%s | STATUS=FAILED | ERROR=%s",
                    action_name,
                    actor_name,
                    exc,
                )
                raise

        return wrapper  # type: ignore[return-value]

    return decorator
