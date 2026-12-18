"""سرویس احراز هویت و مدیریت رمز عبور کاربران."""

from __future__ import annotations

from core.exceptions import AuthenticationError, BusinessRuleError, ValidationError
from core.models.entities import Role, User
from core.storage.base import LibraryRepository
from core.utils.decorators import require_roles
from core.utils.security import hash_password, verify_password
from core.utils.validators import validate_username


class AuthService:
    """مدیریت ورود، اعتبارسنجی و تغییر رمز عبور (در حالت SQLite)."""

    def __init__(self, repo: LibraryRepository) -> None:
        self.repo = repo

    def login(self, username: str, password: str) -> User:
        """احراز هویت کاربر با نام کاربری و رمز عبور همراه با اعتبارسنجی امنیتی ورودی."""
        if not username or not password:
            raise ValidationError("نام کاربری و رمز عبور نمی‌توانند خالی باشند.")
        clean_user = validate_username(username)
        if len(password) > 128 or "\x00" in password:
            raise ValidationError("فرمت رمز عبور نامعتبر است.")
        user = self.repo.get_user_by_username(clean_user)
        if user is None or not verify_password(password, user.password_hash):
            raise AuthenticationError("نام کاربری یا رمز عبور نادرست است.")
        if not user.is_active:
            raise AuthenticationError("حساب کاربری غیرفعال شده است.")
        return user

    def change_password(self, actor: User, old_password: str, new_password: str) -> User:
        """تغییر رمز عبور کاربر جاری؛ فقط در مخزن‌هایی که از آن پشتیبانی می‌کنند (SQLite)."""
        if not self.repo.supports_password_change or not actor.can_change_password:
            raise BusinessRuleError(
                f"تغییر رمز عبور در حالت ذخیره‌سازی '{self.repo.storage_name}' غیرفعال است (کاربران هاردکدشده هستند)."
            )
        if not new_password or len(new_password) < 4:
            raise ValidationError("رمز عبور جدید باید حداقل ۴ کاراکتر باشد.")
        stored = self.repo.get_user_by_id(actor.id)
        if stored is None:
            raise AuthenticationError("کاربر یافت نشد.")
        if not verify_password(old_password, stored.password_hash):
            raise AuthenticationError("رمز عبور فعلی نادرست است.")
        stored.password_hash = hash_password(new_password)
        return self.repo.save_user(stored)

    @require_roles(Role.MANAGER)
    def list_users(self, actor: User) -> list[User]:
        """فهرست کاربران سیستم (فقط مدیر کتابخانه)."""
        return self.repo.list_users()
