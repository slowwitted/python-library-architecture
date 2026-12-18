"""ابزارهای امنیتی برای هش کردن و بررسی رمز عبور با کتابخانه استاندارد پایتون."""

from __future__ import annotations

import hashlib
import hmac
import secrets


def hash_password(password: str, salt: str | None = None) -> str:
    """هش کردن امن رمز عبور با PBKDF2-HMAC-SHA256."""
    actual_salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        actual_salt.encode("utf-8"),
        100_000,
    ).hex()
    return f"pbkdf2_sha256${actual_salt}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    """بررسی تطابق رمز عبور با هش ذخیره‌شده به‌صورت امن (زمان ثابت)."""
    if stored_hash.startswith("pbkdf2_sha256$"):
        parts = stored_hash.split("$")
        if len(parts) != 3:
            return False
        _, salt, expected_hex = parts
        candidate = hash_password(password, salt=salt).split("$")[2]
        return hmac.compare_digest(candidate, expected_hex)
    # پشتیبانی از رمزهای ساده هاردکدشده در صورت نیاز
    return hmac.compare_digest(password, stored_hash)
