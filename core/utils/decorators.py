"""دکوراتورها و ابزارهای کمکی عمومی پایتون برای کنترل دسترسی و ثبت لاگ عملیات."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, TypeVar

from core.exceptions import AuthorizationError
from core.models.entities import Role, User

F = TypeVar("F", bound=Callable[..., Any])


def require_roles(*allowed_roles: Role) -> Callable[[F], F]:
    """دکوراتور بررسی سطح دسترسی نقش کاربر پیش از اجرای متد سرویس.

    فرض بر این است که اولین آرگومان بعد از self (یا آرگومان کلیدی actor) از نوع User است.
    """

    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            actor: User | None = kwargs.get("actor")
            if actor is None and len(args) >= 2 and isinstance(args[1], User):
                actor = args[1]
            if actor is None:
                raise AuthorizationError("احراز هویت کاربر برای این عملیات الزامی است.")
            if not actor.is_active:
                raise AuthorizationError("حساب کاربری غیرفعال است.")
            if actor.role not in allowed_roles:
                allowed_names = ", ".join(r.value for r in allowed_roles)
                raise AuthorizationError(
                    f"نقش '{actor.role.value}' مجوز این عملیات را ندارد. نقش‌های مجاز: {allowed_names}"
                )
            return func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator


def parse_page_selection(selection: str, total_pages: int) -> list[int]:
    """تبدیل رشته انتخاب صفحات (مثلاً '1,3,5-8') به لیست یکتا و مرتب شماره صفحات معتبر."""
    if not selection or not selection.strip():
        return []
    pages: set[int] = set()
    for part in selection.replace("،", ",").split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-")
            if len(bounds) != 2 or not bounds[0].strip().isdigit() or not bounds[1].strip().isdigit():
                raise ValueError(f"فرمت بازه صفحه نامعتبر است: {token}")
            start, end = int(bounds[0].strip()), int(bounds[1].strip())
            if start > end or start < 1 or end > total_pages:
                raise ValueError(f"بازه صفحه خارج از محدوده مجاز (1 تا {total_pages}) است: {token}")
            pages.update(range(start, end + 1))
        else:
            if not token.isdigit():
                raise ValueError(f"شماره صفحه نامعتبر است: {token}")
            page_num = int(token)
            if page_num < 1 or page_num > total_pages:
                raise ValueError(f"شماره صفحه خارج از محدوده مجاز (1 تا {total_pages}) است: {page_num}")
            pages.add(page_num)
    return sorted(pages)
