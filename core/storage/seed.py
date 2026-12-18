"""داده‌های اولیه و کاربران پیش‌فرض کتابخانه برای راه‌اندازی سریع و تست."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from core.models.entities import (
    Book,
    BookType,
    FinanceType,
    FinancialRecord,
    LibraryRules,
    Loan,
    LoanStatus,
    ManuscriptRequest,
    ManuscriptStatus,
    Member,
    Reservation,
    Role,
    User,
)
from core.utils.security import hash_password


# کاربران هاردکدشده برای حالت حافظه موقت و JSON (بدون امکان تغییر رمز)
# و کاربران پیش‌فرض اولیه برای SQLite (با امکان تغییر رمز)
DEFAULT_CREDENTIALS: list[dict[str, str]] = [
    {
        "id": "usr_manager",
        "username": "manager",
        "password": "123",
        "full_name": "دکتر سارا کریمی (مدیر کتابخانه)",
        "role": Role.MANAGER.value,
        "member_id": "",
    },
    {
        "id": "usr_librarian",
        "username": "librarian",
        "password": "123",
        "full_name": "رضا محمدی (متصدی کتابخانه)",
        "role": Role.LIBRARIAN.value,
        "member_id": "",
    },
    {
        "id": "usr_finance",
        "username": "finance",
        "password": "123",
        "full_name": "مریم حسینی (مسئول امور مالی)",
        "role": Role.FINANCE.value,
        "member_id": "",
    },
    {
        "id": "usr_member",
        "username": "member",
        "password": "123",
        "full_name": "علی رضایی (عضو کتابخانه)",
        "role": Role.MEMBER.value,
        "member_id": "mem_001",
    },
]


def build_default_users(can_change_password: bool) -> list[User]:
    """ساخت لیست کاربران پیش‌فرض برای چهار سطح دسترسی."""
    users: list[User] = []
    for item in DEFAULT_CREDENTIALS:
        users.append(
            User(
                id=item["id"],
                username=item["username"],
                password_hash=hash_password(item["password"]),
                full_name=item["full_name"],
                role=Role(item["role"]),
                is_active=True,
                can_change_password=can_change_password,
                member_id=item["member_id"] or None,
            )
        )
    return users


def build_seed_data() -> dict[str, object]:
    """تولید مجموعه داده‌های نمونه شامل اعضا، انواع کتاب‌ها، امانت و پرونده مالی."""
    now = datetime.now(timezone.utc)
    next_year = (now + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S")
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%S")
    due_iso = (now + timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%S")

    members = [
        Member(
            id="mem_001",
            member_code="LIB-1001",
            full_name="علی رضایی",
            national_id="0012345678",
            phone="09121112233",
            email="ali@example.com",
            registered_at=now_iso,
            membership_expires_at=next_year,
            is_active=True,
            user_id="usr_member",
        ),
        Member(
            id="mem_002",
            member_code="LIB-1002",
            full_name="زهرا احمدی",
            national_id="0023456789",
            phone="09123334455",
            email="zahra@example.com",
            registered_at=now_iso,
            membership_expires_at=next_year,
            is_active=True,
        ),
        Member(
            id="mem_003",
            member_code="LIB-1003",
            full_name="حسین مرادی",
            national_id="0034567890",
            phone="09125556677",
            email="hossein@example.com",
            registered_at=now_iso,
            membership_expires_at=next_year,
            is_active=True,
        ),
    ]

    ebook_pages_python = [
        f"صفحه {i} از کتاب «معماری نرم‌افزار با پایتون مدرن»\n\n"
        f"مبحث بخش {i}: اصول طراحی ماژولار، جداسازی لایه‌ها (Core / UI / Storage)، "
        f"استفاده از dataclass، دکوراتورها و الگوهای مخزن داده (Repository Pattern).\n"
        f"این متن جهت مطالعه آنلاین فقط‌خواندنی و شبیه‌سازی پرینت حداکثر ۱۵ صفحه در هر مراجعه است."
        for i in range(1, 31)
    ]

    books = [
        Book(
            id="bk_001",
            isbn="978-600-111-001",
            title="کلیدر (تک‌جلدی گزیده)",
            author="محمود دولت‌آبادی",
            publisher="نشر چشمه",
            year=1398,
            category="ادبیات فارسی",
            book_type=BookType.STANDARD,
            price=450000.0,
            total_copies=4,
            available_copies=3,
            shelf_location="A-12",
            description="گزیده رمان کلاسیک ادبیات معاصر فارسی.",
        ),
        Book(
            id="bk_002",
            isbn="978-600-111-002",
            title="طراحی الگوریتم‌ها",
            author="توماس کورمن",
            publisher="انتشارات دانشگاهی",
            year=1401,
            category="علوم کامپیوتر",
            book_type=BookType.STANDARD,
            price=650000.0,
            total_copies=3,
            available_copies=3,
            shelf_location="C-04",
            description="مرجع جامع ساختمان داده و طراحی الگوریتم.",
        ),
        Book(
            id="bk_003",
            isbn="978-600-111-003",
            title="تاریخ تمدن (دوره ۱۲ جلدی)",
            author="ویل دورانت",
            publisher="انتشارات علمی و فرهنگی",
            year=1395,
            category="تاریخ",
            book_type=BookType.MULTI_VOLUME,
            price=350000.0,
            volumes={
                1: {"total": 3, "available": 3},
                2: {"total": 2, "available": 2},
                3: {"total": 4, "available": 4},
                4: {"total": 3, "available": 3},
                12: {"total": 2, "available": 2},
            },
            shelf_location="H-01",
            description="مجموعه چندجلدی تاریخ تمدن؛ مجاز به امانت جلدهای متفاوت و حداکثر ۱ نسخه از هر جلد.",
        ),
        Book(
            id="bk_004",
            isbn="978-600-111-004",
            title="شاهنامه بایسنقری (نسخه خطی نایاب)",
            author="ابوالقاسم فردوسی",
            publisher="خزانه نسخ خطی",
            year=833,
            category="نسخ خطی",
            book_type=BookType.MANUSCRIPT,
            price=50000000.0,
            total_copies=1,
            available_copies=1,
            is_rare=True,
            shelf_location="M-VAULT-01",
            description="نسخه خطی ارزشمند؛ صرفاً با ثبت در صف انتظار، مجوز و وقت قبلی در سالن مخصوص.",
        ),
        Book(
            id="bk_005",
            isbn="978-600-111-005",
            title="معماری نرم‌افزار با پایتون مدرن (الکترونیکی)",
            author="دکتر آرش راد",
            publisher="نشر دیجیتال",
            year=1403,
            category="برنامه‌نویسی",
            book_type=BookType.EBOOK,
            price=280000.0,
            total_copies=999,
            available_copies=999,
            ebook_pages=ebook_pages_python,
            shelf_location="E-DIGITAL",
            description="کتاب الکترونیکی فقط‌خواندنی در سایت کتابخانه با سقف پرینت ۱۵ صفحه در هر مراجعه.",
        ),
    ]

    loans = [
        Loan(
            id="ln_001",
            member_id="mem_001",
            book_id="bk_001",
            volume_number=None,
            borrowed_at=now_iso,
            due_date=due_iso,
            status=LoanStatus.ACTIVE,
            issued_by="usr_librarian",
        )
    ]

    financial_records = [
        FinancialRecord(
            id="fin_001",
            member_id="mem_001",
            record_type=FinanceType.REGISTRATION,
            amount=200000.0,
            created_at=now_iso,
            is_paid=True,
            paid_at=now_iso,
            description="هزینه ثبت‌نام اولیه عضویت",
            recorded_by="usr_finance",
        ),
        FinancialRecord(
            id="fin_002",
            member_id="mem_002",
            record_type=FinanceType.REGISTRATION,
            amount=200000.0,
            created_at=now_iso,
            is_paid=False,
            description="هزینه ثبت‌نام اولیه عضویت (در انتظار پرداخت)",
            recorded_by="usr_finance",
        ),
    ]

    manuscript_requests = [
        ManuscriptRequest(
            id="ms_001",
            member_id="mem_002",
            book_id="bk_004",
            requested_at=now_iso,
            queue_position=1,
            status=ManuscriptStatus.WAITING_QUEUE,
            notes="درخواست مطالعه پژوهشی فصل رستم و سهراب",
        )
    ]

    reservations: list[Reservation] = []

    return {
        "rules": LibraryRules(),
        "members": members,
        "books": books,
        "loans": loans,
        "reservations": reservations,
        "manuscript_requests": manuscript_requests,
        "financial_records": financial_records,
        "ebook_print_logs": [],
    }
