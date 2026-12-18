"""مدل‌های اصلی دامنه کتابخانه با استفاده از dataclass و StrEnum."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
import uuid


def utc_now_iso() -> str:
    """بازگرداندن زمان فعلی به فرمت استاندارد ISO 8601."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def new_id(prefix: str = "") -> str:
    """تولید شناسه یکتا با پیشوند خوانا."""
    token = uuid.uuid4().hex[:10]
    return f"{prefix}_{token}" if prefix else token


class Role(StrEnum):
    """چهار سطح دسترسی کاربران سیستم کتابخانه."""

    MEMBER = "member"          # کاربر / عضو: مرور کتاب‌ها و امانت
    LIBRARIAN = "librarian"    # متصدی کتابخانه: امانت‌دهی و تحویل
    FINANCE = "finance"        # امور مالی: هزینه‌ها، تمدید، رزرو و جریمه‌ها
    MANAGER = "manager"        # مدیر کتابخانه: دسترسی کامل، قوانین و داشبورد آماری


class BookType(StrEnum):
    """انواع کتاب‌های پشتیبانی‌شده در کتابخانه."""

    STANDARD = "standard"          # کتاب عادی تک‌جلدی
    MULTI_VOLUME = "multi_volume"  # کتاب چندجلدی
    MANUSCRIPT = "manuscript"      # کتاب خطی و نایاب (مطالعه با مجوز و وقت قبلی در سالن مخصوص)
    EBOOK = "ebook"                # کتاب الکترونیکی (فقط‌خواندنی در وب + پرینت محدود)


class LoanStatus(StrEnum):
    """وضعیت رکورد امانت."""

    ACTIVE = "active"
    RETURNED = "returned"
    OVERDUE = "overdue"


class DamageLevel(StrEnum):
    """سطوح مختلف آسیب و خرابی کتاب هنگام تحویل."""

    NONE = "none"
    MINOR = "minor"
    MODERATE = "moderate"
    SEVERE = "severe"
    LOST = "lost"


class FinanceType(StrEnum):
    """انواع تراکنش‌ها و پرونده‌های مالی."""

    REGISTRATION = "registration"
    ANNUAL_RENEWAL = "annual_renewal"
    RESERVATION = "reservation"
    LATE_FINE = "late_fine"
    DAMAGE_FEE = "damage_fee"
    MANUSCRIPT_DAMAGE_FEE = "manuscript_damage_fee"


class ManuscriptStatus(StrEnum):
    """وضعیت درخواست مطالعه کتاب خطی در سالن مخصوص."""

    WAITING_QUEUE = "waiting_queue"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class MemberStatus(StrEnum):
    """وضعیت دسترسی عضو کتابخانه (فعال، محدودشده یا مسدودشده)."""

    ACTIVE = "active"
    RESTRICTED = "restricted"
    BLOCKED = "blocked"


@dataclass
class User:
    """مدل کاربر سیستم برای ورود و کنترل دسترسی."""

    id: str
    username: str
    password_hash: str
    full_name: str
    role: Role
    is_active: bool = True
    can_change_password: bool = False
    member_id: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.role, str):
            self.role = Role(self.role)

    def to_dict(self) -> dict[str, Any]:
        """تبدیل به دیکشنری قابل سریال‌سازی."""
        data = asdict(self)
        data["role"] = self.role.value
        return data

    def to_safe_dict(self) -> dict[str, Any]:
        """تبدیل به دیکشنری بدون ارسال هش رمز عبور."""
        data = self.to_dict()
        data.pop("password_hash", None)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> User:
        """ساخت نمونه از دیکشنری."""
        return cls(
            id=data["id"],
            username=data["username"],
            password_hash=data["password_hash"],
            full_name=data["full_name"],
            role=Role(data["role"]),
            is_active=bool(data.get("is_active", True)),
            can_change_password=bool(data.get("can_change_password", False)),
            member_id=data.get("member_id"),
        )


@dataclass
class Member:
    """مدل عضو کتابخانه همراه با وضعیت محدودیت/مسدودی دستی و خودکار."""

    id: str
    member_code: str
    full_name: str
    national_id: str
    phone: str
    email: str = ""
    registered_at: str = field(default_factory=utc_now_iso)
    membership_expires_at: str = ""
    is_active: bool = True
    user_id: str | None = None
    status: MemberStatus = MemberStatus.ACTIVE
    restriction_reason: str = ""
    restricted_at: str | None = None
    restricted_by: str | None = None
    is_auto_restricted: bool = False
    violation_count: int = 0

    def __post_init__(self) -> None:
        if isinstance(self.status, str):
            self.status = MemberStatus(self.status)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Member:
        return cls(
            id=data["id"],
            member_code=data["member_code"],
            full_name=data["full_name"],
            national_id=data["national_id"],
            phone=data["phone"],
            email=data.get("email", ""),
            registered_at=data.get("registered_at", utc_now_iso()),
            membership_expires_at=data.get("membership_expires_at", ""),
            is_active=bool(data.get("is_active", True)),
            user_id=data.get("user_id"),
            status=MemberStatus(data.get("status", MemberStatus.ACTIVE)),
            restriction_reason=data.get("restriction_reason", ""),
            restricted_at=data.get("restricted_at"),
            restricted_by=data.get("restricted_by"),
            is_auto_restricted=bool(data.get("is_auto_restricted", False)),
            violation_count=int(data.get("violation_count", 0)),
        )


@dataclass
class Book:
    """مدل کتاب شامل کتاب عادی، چندجلدی، خطی و الکترونیکی."""

    id: str
    isbn: str
    title: str
    author: str
    publisher: str
    year: int
    category: str
    book_type: BookType = BookType.STANDARD
    price: float = 300000.0
    total_copies: int = 1
    available_copies: int = 1
    # برای کتاب‌های چندجلدی: نگاشت شماره جلد به {"total": int, "available": int}
    volumes: dict[int, dict[str, int]] = field(default_factory=dict)
    is_rare: bool = False
    # برای کتاب‌های الکترونیکی: متن صفحات جهت نمایش فقط‌خواندنی و شبیه‌سازی پرینت
    ebook_pages: list[str] = field(default_factory=list)
    shelf_location: str = "A-01"
    description: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.book_type, str):
            self.book_type = BookType(self.book_type)
        # تبدیل کلیدهای رشته‌ای (مثلاً پس از بارگذاری از JSON) به عدد صحیح
        normalized_volumes: dict[int, dict[str, int]] = {}
        for vol_key, vol_info in self.volumes.items():
            normalized_volumes[int(vol_key)] = {
                "total": int(vol_info["total"]),
                "available": int(vol_info["available"]),
            }
        self.volumes = normalized_volumes
        if self.book_type == BookType.MULTI_VOLUME and self.volumes:
            self.sync_volume_totals()
        if self.book_type == BookType.MANUSCRIPT:
            self.is_rare = True

    def sync_volume_totals(self) -> None:
        """همگام‌سازی تعداد کل و موجودی کتاب چندجلدی بر اساس جلدها."""
        self.total_copies = sum(v["total"] for v in self.volumes.values())
        self.available_copies = sum(v["available"] for v in self.volumes.values())

    @property
    def is_available(self) -> bool:
        """آیا حداقل یک نسخه از کتاب موجود است؟"""
        if self.book_type == BookType.EBOOK:
            return True
        if self.book_type == BookType.MULTI_VOLUME:
            return any(v["available"] > 0 for v in self.volumes.values())
        return self.available_copies > 0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["book_type"] = self.book_type.value
        data["volumes"] = {str(k): v for k, v in self.volumes.items()}
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Book:
        raw_volumes = data.get("volumes") or {}
        volumes = {
            int(k): {"total": int(v["total"]), "available": int(v["available"])}
            for k, v in raw_volumes.items()
        }
        return cls(
            id=data["id"],
            isbn=data["isbn"],
            title=data["title"],
            author=data["author"],
            publisher=data.get("publisher", ""),
            year=int(data.get("year", 1400)),
            category=data.get("category", "عمومی"),
            book_type=BookType(data.get("book_type", BookType.STANDARD)),
            price=float(data.get("price", 300000.0)),
            total_copies=int(data.get("total_copies", 1)),
            available_copies=int(data.get("available_copies", 1)),
            volumes=volumes,
            is_rare=bool(data.get("is_rare", False)),
            ebook_pages=list(data.get("ebook_pages") or []),
            shelf_location=data.get("shelf_location", "A-01"),
            description=data.get("description", ""),
        )


@dataclass
class Loan:
    """مدل رکورد امانت کتاب."""

    id: str
    member_id: str
    book_id: str
    volume_number: int | None = None
    borrowed_at: str = field(default_factory=utc_now_iso)
    due_date: str = ""
    returned_at: str | None = None
    status: LoanStatus = LoanStatus.ACTIVE
    damage_level: DamageLevel = DamageLevel.NONE
    late_fine: float = 0.0
    damage_fee: float = 0.0
    issued_by: str = ""
    returned_to: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.status, str):
            self.status = LoanStatus(self.status)
        if isinstance(self.damage_level, str):
            self.damage_level = DamageLevel(self.damage_level)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["damage_level"] = self.damage_level.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Loan:
        return cls(
            id=data["id"],
            member_id=data["member_id"],
            book_id=data["book_id"],
            volume_number=data.get("volume_number"),
            borrowed_at=data.get("borrowed_at", utc_now_iso()),
            due_date=data.get("due_date", ""),
            returned_at=data.get("returned_at"),
            status=LoanStatus(data.get("status", LoanStatus.ACTIVE)),
            damage_level=DamageLevel(data.get("damage_level", DamageLevel.NONE)),
            late_fine=float(data.get("late_fine", 0.0)),
            damage_fee=float(data.get("damage_fee", 0.0)),
            issued_by=data.get("issued_by", ""),
            returned_to=data.get("returned_to"),
        )


@dataclass
class Reservation:
    """مدل رزرو کتاب توسط عضو."""

    id: str
    member_id: str
    book_id: str
    volume_number: int | None = None
    created_at: str = field(default_factory=utc_now_iso)
    status: str = "active"  # active, fulfilled, cancelled
    fee_paid: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Reservation:
        return cls(
            id=data["id"],
            member_id=data["member_id"],
            book_id=data["book_id"],
            volume_number=data.get("volume_number"),
            created_at=data.get("created_at", utc_now_iso()),
            status=data.get("status", "active"),
            fee_paid=float(data.get("fee_paid", 0.0)),
        )


@dataclass
class ManuscriptRequest:
    """مدل صف انتظار، مجوز و نوبت‌دهی مطالعه کتاب‌های خطی در سالن مخصوص."""

    id: str
    member_id: str
    book_id: str
    requested_at: str = field(default_factory=utc_now_iso)
    queue_position: int = 1
    status: ManuscriptStatus = ManuscriptStatus.WAITING_QUEUE
    permission_code: str | None = None
    appointment_date: str | None = None
    appointment_slot: str | None = None
    reading_hall: str = "سالن مطالعه نسخ خطی (طبقه ۲)"
    approved_by: str | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.status, str):
            self.status = ManuscriptStatus(self.status)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ManuscriptRequest:
        return cls(
            id=data["id"],
            member_id=data["member_id"],
            book_id=data["book_id"],
            requested_at=data.get("requested_at", utc_now_iso()),
            queue_position=int(data.get("queue_position", 1)),
            status=ManuscriptStatus(data.get("status", ManuscriptStatus.WAITING_QUEUE)),
            permission_code=data.get("permission_code"),
            appointment_date=data.get("appointment_date"),
            appointment_slot=data.get("appointment_slot"),
            reading_hall=data.get("reading_hall", "سالن مطالعه نسخ خطی (طبقه ۲)"),
            approved_by=data.get("approved_by"),
            notes=data.get("notes", ""),
        )


@dataclass
class FinancialRecord:
    """مدل پرونده مالی و تراکنش‌های ثبت‌نام، تمدید، رزرو، جریمه و خسارت."""

    id: str
    member_id: str
    record_type: FinanceType
    amount: float
    created_at: str = field(default_factory=utc_now_iso)
    is_paid: bool = False
    paid_at: str | None = None
    reference_id: str | None = None
    description: str = ""
    recorded_by: str = ""

    def __post_init__(self) -> None:
        if isinstance(self.record_type, str):
            self.record_type = FinanceType(self.record_type)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["record_type"] = self.record_type.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FinancialRecord:
        return cls(
            id=data["id"],
            member_id=data["member_id"],
            record_type=FinanceType(data["record_type"]),
            amount=float(data["amount"]),
            created_at=data.get("created_at", utc_now_iso()),
            is_paid=bool(data.get("is_paid", False)),
            paid_at=data.get("paid_at"),
            reference_id=data.get("reference_id"),
            description=data.get("description", ""),
            recorded_by=data.get("recorded_by", ""),
        )


@dataclass
class LibraryRules:
    """قوانین و تعرفه‌های قابل تنظیم توسط مدیر کتابخانه."""

    max_books_per_member: int = 5
    loan_duration_days: int = 14
    registration_fee: float = 200000.0
    daily_late_fine: float = 10000.0
    annual_renewal_fee: float = 150000.0
    reservation_fee: float = 25000.0
    damage_minor_percent: float = 15.0
    damage_moderate_percent: float = 40.0
    damage_severe_percent: float = 75.0
    damage_lost_percent: float = 120.0
    manuscript_damage_base_fee: float = 5000000.0
    manuscript_damage_multiplier: float = 3.0
    ebook_max_print_pages_per_visit: int = 15
    auto_restrict_unpaid_threshold: float = 500000.0
    auto_block_violation_threshold: int = 2

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LibraryRules:
        return cls(
            max_books_per_member=int(data.get("max_books_per_member", 5)),
            loan_duration_days=int(data.get("loan_duration_days", 14)),
            registration_fee=float(data.get("registration_fee", 200000.0)),
            daily_late_fine=float(data.get("daily_late_fine", 10000.0)),
            annual_renewal_fee=float(data.get("annual_renewal_fee", 150000.0)),
            reservation_fee=float(data.get("reservation_fee", 25000.0)),
            damage_minor_percent=float(data.get("damage_minor_percent", 15.0)),
            damage_moderate_percent=float(data.get("damage_moderate_percent", 40.0)),
            damage_severe_percent=float(data.get("damage_severe_percent", 75.0)),
            damage_lost_percent=float(data.get("damage_lost_percent", 120.0)),
            manuscript_damage_base_fee=float(data.get("manuscript_damage_base_fee", 5000000.0)),
            manuscript_damage_multiplier=float(data.get("manuscript_damage_multiplier", 3.0)),
            ebook_max_print_pages_per_visit=int(data.get("ebook_max_print_pages_per_visit", 15)),
            auto_restrict_unpaid_threshold=float(data.get("auto_restrict_unpaid_threshold", 500000.0)),
            auto_block_violation_threshold=int(data.get("auto_block_violation_threshold", 2)),
        )


@dataclass
class EbookPrintLog:
    """ثبت شبیه‌سازی پرینت صفحات کتاب الکترونیکی در هر مراجعه وب."""

    id: str
    user_id: str
    book_id: str
    visit_session_id: str
    pages: list[int] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EbookPrintLog:
        return cls(
            id=data["id"],
            user_id=data["user_id"],
            book_id=data["book_id"],
            visit_session_id=data["visit_session_id"],
            pages=[int(p) for p in data.get("pages", [])],
            created_at=data.get("created_at", utc_now_iso()),
        )
