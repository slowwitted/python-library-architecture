"""لایه امنیتی و اعتبارسنجی ورودی‌های کاربر (Regex، ضد XSS، ضد SQLi و کنترل نوع داده)."""

from __future__ import annotations

import math
import re

from core.exceptions import ValidationError

# فقط حروف الفبای فارسی/عربی و انگلیسی + فاصله و نیم‌فاصله (بدون عدد و نمادهای مخرب)
NAME_REGEX = re.compile(r"^[A-Za-z\u0600-\u06FF\u200c\s]{2,100}$")

# کدملی دقیقاً ۱۰ رقم به صورت رشته‌ای (حفظ صفر ابتدایی مثل 0012345678)
NATIONAL_ID_REGEX = re.compile(r"^\d{10}$")

# شماره تلفن ایران (موبایل 09xxxxxxxxx یا +989xxxxxxxxx یا تلفن ثابت 11 رقمی با 0)
PHONE_REGEX = re.compile(r"^(?:09\d{9}|\+989\d{9}|0\d{10})$")

# ایمیل استاندارد
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}$")

# نام کاربری مجاز (فقط حروف انگلیسی، عدد، نقطه، خط تیره و زیرخط)
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")

# شابک معتبر
ISBN_REGEX = re.compile(r"^[0-9Xx\- ]{10,25}$")

# تاریخ استاندارد YYYY-MM-DD (شمسی یا میلادی)
DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# بازه زمانی مثل 10:00-12:00
TIME_SLOT_REGEX = re.compile(r"^\d{2}:\d{2}-\d{2}:\d{2}$")

# الگوهای خطرناک تزریق اسکریپت (XSS) یا کاراکترهای کنترلی
DANGEROUS_PATTERN = re.compile(
    r"(<\s*script|</\s*script|<\s*iframe|javascript\s*:|on\w+\s*=|\x00)",
    re.IGNORECASE,
)


def sanitize_safe_text(value: str, field_name: str, max_len: int = 300, required: bool = False) -> str:
    """پاک‌سازی و بررسی متن عمومی در برابر تگ‌های مخرب XSS و طول غیرمجاز."""
    if not isinstance(value, str):
        raise ValidationError(f"فیلد '{field_name}' باید از نوع متن باشد.")
    cleaned = value.strip()
    if required and not cleaned:
        raise ValidationError(f"فیلد '{field_name}' نمی‌تواند خالی باشد.")
    if len(cleaned) > max_len:
        raise ValidationError(f"طول فیلد '{field_name}' نباید بیش از {max_len} کاراکتر باشد.")
    if DANGEROUS_PATTERN.search(cleaned):
        raise ValidationError(f"ورودی فیلد '{field_name}' حاوی کاراکترها یا کدهای غیرمجاز و ناامن است.")
    return cleaned


def validate_person_name(name: str, field_name: str = "نام و نام خانوادگی") -> str:
    """اعتبارسنجی نام شخص: فقط حروف الفبا (فارسی/انگلیسی) و فاصله؛ بدون عدد یا نماد."""
    cleaned = sanitize_safe_text(name, field_name, max_len=100, required=True)
    if not NAME_REGEX.fullmatch(cleaned):
        raise ValidationError(
            f"فیلد '{field_name}' فقط می‌تواند شامل حروف الفبا (فارسی یا انگلیسی) و فاصله باشد (حداقل ۲ کاراکتر)."
        )
    return cleaned


def validate_national_id(national_id: str) -> str:
    """اعتبارسنجی کدملی به صورت رشته ۱۰ رقمی (برای حفظ صفرهای ابتدایی)."""
    if not isinstance(national_id, str):
        raise ValidationError("کدملی باید به صورت رشته متنی ارسال شود تا صفر ابتدایی آن حفظ گردد.")
    cleaned = national_id.strip()
    if not NATIONAL_ID_REGEX.fullmatch(cleaned):
        raise ValidationError("کدملی باید دقیقاً ۱۰ رقم عددی باشد (مثال: 0012345678).")
    return cleaned


def validate_phone(phone: str) -> str:
    """اعتبارسنجی شماره تلفن با Regex."""
    if not isinstance(phone, str):
        raise ValidationError("شماره تلفن باید به صورت رشته متنی باشد.")
    cleaned = phone.strip()
    if not PHONE_REGEX.fullmatch(cleaned):
        raise ValidationError("فرمت شماره تلفن نامعتبر است (مثال معتبر: 09121234567 یا +989121234567).")
    return cleaned


def validate_email(email: str, required: bool = False) -> str:
    """اعتبارسنجی ایمیل با Regex."""
    if not isinstance(email, str):
        raise ValidationError("ایمیل باید به صورت رشته متنی باشد.")
    cleaned = email.strip()
    if not cleaned:
        if required:
            raise ValidationError("وارد کردن ایمیل الزامی است.")
        return ""
    if len(cleaned) > 150 or not EMAIL_REGEX.fullmatch(cleaned):
        raise ValidationError("فرمت ایمیل نامعتبر است (مثال: user@example.com).")
    return cleaned


def validate_username(username: str) -> str:
    """اعتبارسنجی نام کاربری جهت جلوگیری از تزریق کاراکترهای غیرمجاز."""
    if not isinstance(username, str):
        raise ValidationError("نام کاربری باید از نوع متن باشد.")
    cleaned = username.strip()
    if not USERNAME_REGEX.fullmatch(cleaned):
        raise ValidationError("نام کاربری باید بین ۳ تا ۳۲ کاراکتر و شامل حروف انگلیسی، عدد، نقطه، خط‌تیره یا زیرخط باشد.")
    return cleaned


def validate_isbn(isbn: str) -> str:
    """اعتبارسنجی شابک کتاب."""
    cleaned = sanitize_safe_text(isbn, "شابک", max_len=25, required=True)
    if not ISBN_REGEX.fullmatch(cleaned):
        raise ValidationError("فرمت شابک نامعتبر است (فقط عدد و خط تیره، حداقل ۱۰ کاراکتر).")
    return cleaned


def validate_date_str(date_str: str, field_name: str = "تاریخ") -> str:
    """اعتبارسنجی تاریخ با فرمت YYYY-MM-DD."""
    cleaned = sanitize_safe_text(date_str, field_name, max_len=20, required=True)
    if not DATE_REGEX.fullmatch(cleaned):
        raise ValidationError(f"فرمت {field_name} باید به شکل YYYY-MM-DD باشد (مثال: 1405-10-15).")
    return cleaned


def validate_time_slot(slot: str) -> str:
    """اعتبارسنجی بازه زمانی با فرمت HH:MM-HH:MM."""
    cleaned = sanitize_safe_text(slot, "بازه زمانی", max_len=20, required=True)
    if not TIME_SLOT_REGEX.fullmatch(cleaned):
        raise ValidationError("فرمت بازه زمانی باید به شکل HH:MM-HH:MM باشد (مثال: 10:00-12:00).")
    return cleaned


def validate_non_negative_float(value: object, field_name: str, max_val: float = 1e12) -> float:
    """اعتبارسنجی عدد اعشاری غیرمنفی و متناهی (جلوگیری از NaN/Infinity)."""
    try:
        fv = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"مقدار '{field_name}' باید عدد معتبر باشد.") from exc
    if not math.isfinite(fv) or fv < 0 or fv > max_val:
        raise ValidationError(f"مقدار '{field_name}' خارج از بازه مجاز است.")
    return fv


def validate_positive_int(value: object, field_name: str, max_val: int = 100000) -> int:
    """اعتبارسنجی عدد صحیح مثبت در بازه مجاز."""
    try:
        iv = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"مقدار '{field_name}' باید عدد صحیح باشد.") from exc
    if iv <= 0 or iv > max_val:
        raise ValidationError(f"مقدار '{field_name}' باید بین ۱ تا {max_val} باشد.")
    return iv
