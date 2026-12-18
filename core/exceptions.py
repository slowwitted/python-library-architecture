"""استثناهای اختصاصی دامنه سیستم مدیریت کتابخانه."""

from __future__ import annotations


class LibraryError(Exception):
    """کلاس پایه تمام خطاهای سیستم کتابخانه."""

    def __init__(self, message: str, code: str = "LIBRARY_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class AuthenticationError(LibraryError):
    """خطای احراز هویت (نام کاربری یا رمز عبور نادرست)."""

    def __init__(self, message: str = "نام کاربری یا رمز عبور نادرست است.") -> None:
        super().__init__(message, code="AUTH_ERROR")


class AuthorizationError(LibraryError):
    """خطای عدم دسترسی نقش کاربر به عملیات موردنظر."""

    def __init__(self, message: str = "شما مجوز انجام این عملیات را ندارید.") -> None:
        super().__init__(message, code="FORBIDDEN")


class ValidationError(LibraryError):
    """خطای اعتبارسنجی ورودی‌ها."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="VALIDATION_ERROR")


class NotFoundError(LibraryError):
    """خطای یافت نشدن موجودیت در مخزن داده."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="NOT_FOUND")


class BusinessRuleError(LibraryError):
    """خطای نقض قوانین کسب‌وکار کتابخانه (سقف امانت، نسخه تکراری و...)."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="BUSINESS_RULE_ERROR")


class StorageError(LibraryError):
    """خطای لایه ذخیره‌سازی داده."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="STORAGE_ERROR")
