"""سرویس جامع مدیریت کتابخانه (قوانین، کتاب‌ها، اعضا، امانت، خطی، الکترونیکی، مالی، جستجو و آمار)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Iterator

from core.exceptions import BusinessRuleError, NotFoundError, ValidationError
from core.models.entities import (
    Book,
    BookType,
    DamageLevel,
    EbookPrintLog,
    FinanceType,
    FinancialRecord,
    LibraryRules,
    Loan,
    LoanStatus,
    ManuscriptRequest,
    ManuscriptStatus,
    Member,
    MemberStatus,
    Reservation,
    Role,
    User,
    new_id,
    utc_now_iso,
)
from core.storage.base import LibraryRepository
from core.utils.decorators import parse_page_selection, require_roles
from core.utils.exporter import export_to_csv_bytes, export_to_excel_xml_bytes
from core.utils.logger import audit_action
from core.utils.validators import (
    sanitize_safe_text,
    validate_date_str,
    validate_email,
    validate_isbn,
    validate_national_id,
    validate_non_negative_float,
    validate_person_name,
    validate_phone,
    validate_positive_int,
    validate_time_slot,
)


class LibraryService:
    """نقطه دسترسی واحد منطق کسب‌وکار برای تمام پلتفرم‌ها (Terminal, Tkinter, Web)."""

    def __init__(self, repo: LibraryRepository) -> None:
        self.repo = repo

    # =========================================================================
    # ۱. مدیریت قوانین (مخصوص مدیر کتابخانه)
    # =========================================================================
    def get_rules(self) -> LibraryRules:
        """دریافت قوانین جاری کتابخانه."""
        return self.repo.get_rules()

    @require_roles(Role.MANAGER)
    @audit_action("update_rules")
    def update_rules(self, actor: User, **updates: object) -> LibraryRules:
        """به‌روزرسانی قوانین کتابخانه با اعتبارسنجی امنیتی مقادیر (فقط مدیر)."""
        rules = self.repo.get_rules()
        for key, value in updates.items():
            if not hasattr(rules, key):
                raise ValidationError(f"فیلد قانون نامعتبر است: {key}")
            if isinstance(getattr(rules, key), int):
                iv = validate_positive_int(value, key, max_val=1000)
                setattr(rules, key, iv)
            else:
                fv = validate_non_negative_float(value, key)
                setattr(rules, key, fv)
        return self.repo.save_rules(rules)

    def calculate_damage_fee(
        self,
        book: Book,
        damage_level: DamageLevel,
        rules: LibraryRules | None = None,
    ) -> float:
        """محاسبه هزینه خرابی و آسیب کتاب بر اساس سطح آسیب و نوع کتاب (عادی یا خطی/نایاب)."""
        if damage_level == DamageLevel.NONE:
            return 0.0
        active_rules = rules or self.repo.get_rules()
        percent_map = {
            DamageLevel.MINOR: active_rules.damage_minor_percent,
            DamageLevel.MODERATE: active_rules.damage_moderate_percent,
            DamageLevel.SEVERE: active_rules.damage_severe_percent,
            DamageLevel.LOST: active_rules.damage_lost_percent,
        }
        base_damage = book.price * (percent_map[damage_level] / 100.0)
        if book.is_rare or book.book_type == BookType.MANUSCRIPT:
            return round(
                active_rules.manuscript_damage_base_fee
                + (base_damage * active_rules.manuscript_damage_multiplier),
                2,
            )
        return round(base_damage, 2)

    # =========================================================================
    # ۲. مدیریت اعضا و تمدید عضویت
    # =========================================================================
    @require_roles(Role.LIBRARIAN, Role.FINANCE, Role.MANAGER)
    def list_members(self, actor: User) -> list[Member]:
        return self.repo.list_members()

    @require_roles(Role.LIBRARIAN, Role.FINANCE, Role.MANAGER)
    def register_member(
        self,
        actor: User,
        full_name: str,
        national_id: str,
        phone: str,
        email: str = "",
        paid_immediately: bool = False,
    ) -> tuple[Member, FinancialRecord]:
        """ثبت‌نام عضو جدید با اعتبارسنجی کامل نام، کدملی متنی، تلفن و ایمیل و ایجاد پرونده مالی."""
        clean_name = validate_person_name(full_name, "نام و نام خانوادگی")
        clean_nid = validate_national_id(national_id)
        clean_phone = validate_phone(phone)
        clean_email = validate_email(email, required=False)

        for existing in self.repo.list_members():
            if existing.national_id == clean_nid:
                raise BusinessRuleError("عضوی با این کدملی قبلاً ثبت شده است.")

        now = datetime.now(timezone.utc)
        expires = (now + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S")
        code_num = 1001 + len(self.repo.list_members())
        member = Member(
            id=new_id("mem"),
            member_code=f"LIB-{code_num}",
            full_name=clean_name,
            national_id=clean_nid,
            phone=clean_phone,
            email=clean_email,
            registered_at=now.strftime("%Y-%m-%dT%H:%M:%S"),
            membership_expires_at=expires,
            is_active=True,
        )
        self.repo.save_member(member)

        rules = self.repo.get_rules()
        fin = FinancialRecord(
            id=new_id("fin"),
            member_id=member.id,
            record_type=FinanceType.REGISTRATION,
            amount=rules.registration_fee,
            is_paid=paid_immediately,
            paid_at=utc_now_iso() if paid_immediately else None,
            reference_id=member.id,
            description=f"هزینه ثبت‌نام عضویت ({member.full_name})",
            recorded_by=actor.id,
        )
        self.repo.save_financial_record(fin)
        return member, fin

    @require_roles(Role.FINANCE, Role.MANAGER)
    def renew_membership(
        self,
        actor: User,
        member_id: str,
        paid_immediately: bool = True,
    ) -> tuple[Member, FinancialRecord]:
        """تمدید سالانه عضویت و ثبت هزینه تمدید در پرونده مالی."""
        member = self.repo.get_member(member_id)
        if member is None:
            raise NotFoundError("عضو موردنظر یافت نشد.")
        now = datetime.now(timezone.utc)
        try:
            current_exp = datetime.strptime(member.membership_expires_at, "%Y-%m-%dT%H:%M:%S").replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            current_exp = now
        base_date = max(now, current_exp)
        member.membership_expires_at = (base_date + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S")
        member.is_active = True
        if member.is_auto_restricted and member.status != MemberStatus.ACTIVE:
            member.status = MemberStatus.ACTIVE
            member.restriction_reason = ""
            member.restricted_at = None
            member.restricted_by = None
            member.is_auto_restricted = False
        self.repo.save_member(member)
        # ارزیابی مجدد در صورت وجود دلایل دیگر (مثل بدهی یا تخلف)
        member = self.evaluate_member_restrictions(member.id)

        rules = self.repo.get_rules()
        fin = FinancialRecord(
            id=new_id("fin"),
            member_id=member.id,
            record_type=FinanceType.ANNUAL_RENEWAL,
            amount=rules.annual_renewal_fee,
            is_paid=paid_immediately,
            paid_at=utc_now_iso() if paid_immediately else None,
            reference_id=member.id,
            description=f"تمدید سالانه عضویت ({member.full_name})",
            recorded_by=actor.id,
        )
        self.repo.save_financial_record(fin)
        return member, fin

    # =========================================================================
    # ۲.۵. محدودسازی و مسدودسازی اعضا (خودکار و دستی از داشبورد مدیریت)
    # =========================================================================
    def evaluate_member_restrictions(
        self,
        member_id: str,
        now_dt: datetime | None = None,
    ) -> Member:
        """بررسی خودکار وضعیت عضو (انقضای اعتبار سالانه، تأخیر، بدهی، تخلف/آسیب) و اعمال محدودیت یا مسدودی."""
        member = self.repo.get_member(member_id)
        if member is None:
            raise NotFoundError("عضو موردنظر یافت نشد.")

        # اگر مدیر به‌صورت دستی عضو را محدود/مسدود کرده باشد، تصمیم دستی حفظ می‌شود
        if member.status != MemberStatus.ACTIVE and not member.is_auto_restricted:
            return member

        rules = self.repo.get_rules()
        now = now_dt or datetime.now(timezone.utc)
        reasons_block: list[str] = []
        reasons_restrict: list[str] = []

        # ۱) بررسی انقضای اعتبار عضویت سالانه
        if member.membership_expires_at:
            try:
                exp_dt = datetime.strptime(member.membership_expires_at, "%Y-%m-%dT%H:%M:%S").replace(
                    tzinfo=timezone.utc
                )
                if now > exp_dt:
                    reasons_block.append("انقضای اعتبار عضویت سالانه")
            except ValueError:
                pass

        # ۲) بررسی تعداد تخلفات و آسیب به کتاب‌ها
        if member.violation_count >= rules.auto_block_violation_threshold:
            reasons_block.append(
                f"تکرار تخلف یا آسیب به کتاب‌ها ({member.violation_count} مورد)"
            )

        # ۳) بررسی امانت‌های دارای تأخیر سررسید
        overdue_loans = 0
        for l in self.repo.list_loans():
            if l.member_id == member.id and l.status == LoanStatus.ACTIVE and l.due_date:
                try:
                    due_dt = datetime.strptime(l.due_date, "%Y-%m-%dT%H:%M:%S").replace(
                        tzinfo=timezone.utc
                    )
                    if now > due_dt:
                        overdue_loans += 1
                except ValueError:
                    pass
        if overdue_loans > 0:
            reasons_restrict.append(f"دارای {overdue_loans} کتاب امانتی با تأخیر سررسید")

        # ۴) بررسی بدهی مالی تسویه‌نشده بیش از سقف مجاز
        unpaid_total = sum(
            f.amount for f in self.repo.list_financial_records()
            if f.member_id == member.id and not f.is_paid
        )
        if unpaid_total >= rules.auto_restrict_unpaid_threshold:
            reasons_restrict.append(f"بدهی مالی تسویه‌نشده ({unpaid_total:,.0f} تومان)")

        if reasons_block:
            member.status = MemberStatus.BLOCKED
            member.is_active = False
            member.restriction_reason = " | ".join(reasons_block + reasons_restrict)
            member.restricted_at = now.strftime("%Y-%m-%dT%H:%M:%S")
            member.restricted_by = "AUTO_SYSTEM"
            member.is_auto_restricted = True
        elif reasons_restrict:
            member.status = MemberStatus.RESTRICTED
            member.is_active = True
            member.restriction_reason = " | ".join(reasons_restrict)
            member.restricted_at = now.strftime("%Y-%m-%dT%H:%M:%S")
            member.restricted_by = "AUTO_SYSTEM"
            member.is_auto_restricted = True
        elif member.is_auto_restricted:
            # رفع خودکار محدودیت در صورت برطرف شدن تمام دلایل
            member.status = MemberStatus.ACTIVE
            member.is_active = True
            member.restriction_reason = ""
            member.restricted_at = None
            member.restricted_by = None
            member.is_auto_restricted = False

        return self.repo.save_member(member)

    @require_roles(Role.MANAGER)
    @audit_action("set_member_restriction")
    def set_member_restriction(
        self,
        actor: User,
        member_id: str,
        status: MemberStatus,
        reason: str = "",
        reset_violations: bool = False,
    ) -> Member:
        """محدود کردن، مسدود کردن یا رفع مسدودیت دستی عضو از داشبورد مدیریت."""
        member = self.repo.get_member(member_id)
        if member is None:
            raise NotFoundError("عضو موردنظر یافت نشد.")
        clean_reason = sanitize_safe_text(reason, "دلیل محدودیت/مسدودیت", max_len=300, required=(status != MemberStatus.ACTIVE))

        member.status = status
        member.is_auto_restricted = False
        if status == MemberStatus.ACTIVE:
            member.is_active = True
            member.restriction_reason = ""
            member.restricted_at = None
            member.restricted_by = None
            if reset_violations:
                member.violation_count = 0
        else:
            member.is_active = status != MemberStatus.BLOCKED
            member.restriction_reason = clean_reason
            member.restricted_at = utc_now_iso()
            member.restricted_by = actor.id
        return self.repo.save_member(member)

    @require_roles(Role.MANAGER)
    def run_auto_restriction_audit(self, actor: User) -> list[Member]:
        """اجرای بررسی خودکار روی کل اعضا و به‌روزرسانی وضعیت محدودیت/مسدودیت‌ها."""
        updated: list[Member] = []
        for m in self.repo.list_members():
            updated.append(self.evaluate_member_restrictions(m.id))
        return updated

    def _assert_member_allowed(self, member_id: str) -> Member:
        """بررسی خودکار و مسدودسازی عملیات برای اعضای محدودشده یا مسدودشده."""
        member = self.evaluate_member_restrictions(member_id)
        if member.status == MemberStatus.BLOCKED or not member.is_active:
            raise BusinessRuleError(
                f"حساب عضو '{member.full_name}' مسدود است. دلیل: {member.restriction_reason or 'مسدودیت مدیریتی'}"
            )
        if member.status == MemberStatus.RESTRICTED:
            raise BusinessRuleError(
                f"حساب عضو '{member.full_name}' محدود شده و امکان ثبت درخواست جدید ندارد. دلیل: {member.restriction_reason}"
            )
        return member

    # =========================================================================
    # ۳. مدیریت کتاب‌ها
    # =========================================================================
    def list_books(self) -> list[Book]:
        """فهرست تمام کتاب‌های کتابخانه (قابل مشاهده برای همه نقش‌ها)."""
        return self.repo.list_books()

    def list_available_books(self) -> list[Book]:
        """فهرست کتاب‌های دارای موجودی."""
        return [b for b in self.repo.list_books() if b.is_available]

    @require_roles(Role.LIBRARIAN, Role.MANAGER)
    def add_book(
        self,
        actor: User,
        isbn: str,
        title: str,
        author: str,
        publisher: str,
        year: int,
        category: str,
        book_type: BookType = BookType.STANDARD,
        price: float = 300000.0,
        total_copies: int = 1,
        volumes: dict[int, int] | None = None,
        is_rare: bool = False,
        ebook_pages: list[str] | None = None,
        shelf_location: str = "A-01",
        description: str = "",
    ) -> Book:
        """افزودن کتاب جدید (عادی، چندجلدی، خطی یا الکترونیکی) با اعتبارسنجی امنیتی ورودی‌ها."""
        clean_isbn = validate_isbn(isbn)
        clean_title = sanitize_safe_text(title, "عنوان کتاب", max_len=200, required=True)
        clean_author = validate_person_name(author, "نام نویسنده")
        clean_publisher = sanitize_safe_text(publisher, "ناشر", max_len=120, required=False)
        clean_category = sanitize_safe_text(category or "عمومی", "دسته‌بندی", max_len=80, required=True)
        clean_shelf = sanitize_safe_text(shelf_location or "A-01", "محل قفسه", max_len=40, required=True)
        clean_desc = sanitize_safe_text(description, "توضیحات", max_len=1000, required=False)
        clean_price = validate_non_negative_float(price, "قیمت کتاب")
        clean_year = validate_positive_int(year, "سال انتشار", max_val=2500)

        vol_map: dict[int, dict[str, int]] = {}
        if book_type == BookType.MULTI_VOLUME:
            if not volumes:
                raise ValidationError("برای کتاب چندجلدی باید حداقل یک جلد و تعداد نسخه مشخص شود.")
            for vol_num, copies in volumes.items():
                vn = validate_positive_int(vol_num, "شماره جلد", max_val=500)
                cp = validate_positive_int(copies, "تعداد نسخه جلد", max_val=5000)
                vol_map[vn] = {"total": cp, "available": cp}
        elif book_type == BookType.EBOOK:
            total_copies = 999
        else:
            total_copies = validate_positive_int(total_copies, "تعداد نسخه‌ها", max_val=5000)

        book = Book(
            id=new_id("bk"),
            isbn=clean_isbn,
            title=clean_title,
            author=clean_author,
            publisher=clean_publisher,
            year=clean_year,
            category=clean_category,
            book_type=book_type,
            price=clean_price,
            total_copies=int(total_copies),
            available_copies=int(total_copies),
            volumes=vol_map,
            is_rare=is_rare or book_type == BookType.MANUSCRIPT,
            ebook_pages=ebook_pages or [],
            shelf_location=clean_shelf,
            description=clean_desc,
        )
        return self.repo.save_book(book)

    @require_roles(Role.MANAGER)
    def delete_book(self, actor: User, book_id: str) -> bool:
        """حذف کتاب در صورت نداشتن امانت فعال (فقط مدیر)."""
        active_loans = [
            l for l in self.repo.list_loans()
            if l.book_id == book_id and l.status == LoanStatus.ACTIVE
        ]
        if active_loans:
            raise BusinessRuleError("امکان حذف کتابی که در حال حاضر در امانت است وجود ندارد.")
        return self.repo.delete_book(book_id)

    # =========================================================================
    # ۴. امانت‌دهی و تحویل کتاب (شامل سیاست کتاب‌های چندجلدی)
    # =========================================================================
    def _resolve_target_member_id(self, actor: User, member_id: str | None) -> str:
        """تشخیص شناسه عضو هدف؛ عضو عادی فقط برای خودش مجاز است."""
        if actor.role == Role.MEMBER:
            if not actor.member_id:
                raise BusinessRuleError("حساب کاربری شما به هیچ عضو کتابخانه‌ای متصل نیست.")
            if member_id and member_id != actor.member_id:
                raise BusinessRuleError("کاربر عادی فقط می‌تواند برای حساب عضویت خودش عملیات انجام دهد.")
            return actor.member_id
        if not member_id:
            raise ValidationError("شناسه عضو باید مشخص شود.")
        return member_id

    @require_roles(Role.MEMBER, Role.LIBRARIAN, Role.MANAGER)
    def borrow_book(
        self,
        actor: User,
        book_id: str,
        member_id: str | None = None,
        volume_number: int | None = None,
    ) -> Loan:
        """امانت گرفتن کتاب با رعایت کامل قوانین سقف امانت، محدودیت عضو و سیاست چندجلدی‌ها."""
        target_member_id = self._resolve_target_member_id(actor, member_id)
        member = self._assert_member_allowed(target_member_id)

        book = self.repo.get_book(book_id)
        if book is None:
            raise NotFoundError("کتاب موردنظر یافت نشد.")

        # کتاب خطی و الکترونیکی از مسیر امانت فیزیکی خارج هستند
        if book.book_type == BookType.MANUSCRIPT:
            raise BusinessRuleError(
                "کتاب‌های خطی قابل امانت بردن نیستند؛ لطفاً درخواست مطالعه در سالن مخصوص ثبت کنید."
            )
        if book.book_type == BookType.EBOOK:
            raise BusinessRuleError(
                "کتاب‌های الکترونیکی فقط‌خواندنی در نسخه وب هستند و نیاز به امانت فیزیکی ندارند."
            )

        rules = self.repo.get_rules()
        active_member_loans = [
            l for l in self.repo.list_loans()
            if l.member_id == member.id and l.status in (LoanStatus.ACTIVE, LoanStatus.OVERDUE)
        ]

        # هر جلد از یک کتاب چندجلدی به‌عنوان ۱ کتاب در سقف مجاز شمارش می‌شود
        if len(active_member_loans) >= rules.max_books_per_member:
            raise BusinessRuleError(
                f"سقف مجاز امانت عضو ({rules.max_books_per_member} کتاب/جلد) تکمیل شده است."
            )

        if book.book_type == BookType.MULTI_VOLUME:
            if volume_number is None:
                raise ValidationError("برای کتاب چندجلدی باید شماره جلد موردنظر مشخص شود.")
            vol_num = int(volume_number)
            if vol_num not in book.volumes:
                raise NotFoundError(f"جلد شماره {vol_num} برای این کتاب تعریف نشده است.")
            # عضو می‌تواند جلدهای متفاوت (مثلاً ۱، ۴ و ۱۲) بگیرد ولی بیش از ۱ نسخه از یک جلد خیر
            duplicate_vol = any(
                l.book_id == book.id and l.volume_number == vol_num for l in active_member_loans
            )
            if duplicate_vol:
                raise BusinessRuleError(
                    f"عضو نمی‌تواند بیش از یک نسخه از جلد {vol_num} کتاب '{book.title}' را هم‌زمان امانت بگیرد."
                )
            if book.volumes[vol_num]["available"] <= 0:
                raise BusinessRuleError(f"موجودی جلد {vol_num} کتاب '{book.title}' به اتمام رسیده است.")
            book.volumes[vol_num]["available"] -= 1
            book.sync_volume_totals()
        else:
            # کتاب تک‌جلدی: عضو نمی‌تواند بیش از یک نسخه از یک کتاب ببرد
            duplicate_book = any(l.book_id == book.id for l in active_member_loans)
            if duplicate_book:
                raise BusinessRuleError(
                    f"عضو نمی‌تواند بیش از یک نسخه از کتاب '{book.title}' را هم‌زمان امانت بگیرد."
                )
            if book.available_copies <= 0:
                raise BusinessRuleError(f"نسخه موجودی از کتاب '{book.title}' در کتابخانه نیست.")
            book.available_copies -= 1
            volume_number = None

        self.repo.save_book(book)

        now = datetime.now(timezone.utc)
        due = now + timedelta(days=rules.loan_duration_days)
        loan = Loan(
            id=new_id("ln"),
            member_id=member.id,
            book_id=book.id,
            volume_number=volume_number,
            borrowed_at=now.strftime("%Y-%m-%dT%H:%M:%S"),
            due_date=due.strftime("%Y-%m-%dT%H:%M:%S"),
            status=LoanStatus.ACTIVE,
            issued_by=actor.id,
        )
        return self.repo.save_loan(loan)

    @require_roles(Role.LIBRARIAN, Role.MANAGER)
    def return_book(
        self,
        actor: User,
        loan_id: str,
        damage_level: DamageLevel = DamageLevel.NONE,
        return_time_iso: str | None = None,
    ) -> dict[str, object]:
        """تحویل گرفتن کتاب امانت‌داده‌شده و محاسبه خودکار جریمه تأخیر و خسارت."""
        loan = self.repo.get_loan(loan_id)
        if loan is None:
            raise NotFoundError("رکورد امانت یافت نشد.")
        if loan.status == LoanStatus.RETURNED:
            raise BusinessRuleError("این کتاب قبلاً تحویل داده شده است.")

        book = self.repo.get_book(loan.book_id)
        if book is None:
            raise NotFoundError("کتاب مرتبط با امانت یافت نشد.")

        rules = self.repo.get_rules()
        now_dt = (
            datetime.strptime(return_time_iso, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            if return_time_iso
            else datetime.now(timezone.utc)
        )
        due_dt = datetime.strptime(loan.due_date, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        overdue_days = max(0, (now_dt.date() - due_dt.date()).days)
        late_fine = round(overdue_days * rules.daily_late_fine, 2)
        damage_fee = self.calculate_damage_fee(book, damage_level, rules)

        # بازگرداندن موجودی در صورتی که کتاب مفقود نشده باشد
        if damage_level != DamageLevel.LOST:
            if book.book_type == BookType.MULTI_VOLUME and loan.volume_number is not None:
                book.volumes[loan.volume_number]["available"] += 1
                book.sync_volume_totals()
            else:
                book.available_copies += 1
            self.repo.save_book(book)

        loan.returned_at = now_dt.strftime("%Y-%m-%dT%H:%M:%S")
        loan.status = LoanStatus.RETURNED
        loan.damage_level = damage_level
        loan.late_fine = late_fine
        loan.damage_fee = damage_fee
        loan.returned_to = actor.id
        self.repo.save_loan(loan)

        created_finances: list[FinancialRecord] = []
        if late_fine > 0:
            fin_late = FinancialRecord(
                id=new_id("fin"),
                member_id=loan.member_id,
                record_type=FinanceType.LATE_FINE,
                amount=late_fine,
                is_paid=False,
                reference_id=loan.id,
                description=f"جریمه تأخیر ({overdue_days} روز) برای کتاب '{book.title}'",
                recorded_by=actor.id,
            )
            self.repo.save_financial_record(fin_late)
            created_finances.append(fin_late)

        if damage_fee > 0:
            fin_type = (
                FinanceType.MANUSCRIPT_DAMAGE_FEE
                if (book.is_rare or book.book_type == BookType.MANUSCRIPT)
                else FinanceType.DAMAGE_FEE
            )
            fin_dmg = FinancialRecord(
                id=new_id("fin"),
                member_id=loan.member_id,
                record_type=fin_type,
                amount=damage_fee,
                is_paid=False,
                reference_id=loan.id,
                description=f"خسارت سطح '{damage_level.value}' برای کتاب '{book.title}'",
                recorded_by=actor.id,
            )
            self.repo.save_financial_record(fin_dmg)
            created_finances.append(fin_dmg)

        # ثبت خودکار تخلف در صورت آسیب متوسط/شدید/مفقودی یا تأخیر و ارزیابی خودکار محدودیت عضو
        member_obj = self.repo.get_member(loan.member_id)
        if member_obj is not None:
            added_violations = 0
            if damage_level in (DamageLevel.MODERATE, DamageLevel.SEVERE, DamageLevel.LOST):
                added_violations += 2 if damage_level in (DamageLevel.SEVERE, DamageLevel.LOST) else 1
            if overdue_days > 0:
                added_violations += 1
            if added_violations > 0:
                member_obj.violation_count += added_violations
                self.repo.save_member(member_obj)
            self.evaluate_member_restrictions(member_obj.id, now_dt=now_dt)

        return {
            "loan": loan,
            "overdue_days": overdue_days,
            "late_fine": late_fine,
            "damage_fee": damage_fee,
            "financial_records": created_finances,
        }

    # =========================================================================
    # ۵. رزرو کتاب
    # =========================================================================
    @require_roles(Role.MEMBER, Role.LIBRARIAN, Role.FINANCE, Role.MANAGER)
    def reserve_book(
        self,
        actor: User,
        book_id: str,
        member_id: str | None = None,
        volume_number: int | None = None,
    ) -> tuple[Reservation, FinancialRecord]:
        """رزرو کتاب توسط عضو و ثبت هزینه رزرو در پرونده مالی."""
        target_member_id = self._resolve_target_member_id(actor, member_id)
        self._assert_member_allowed(target_member_id)
        book = self.repo.get_book(book_id)
        if book is None:
            raise NotFoundError("کتاب یافت نشد.")
        if book.book_type in (BookType.MANUSCRIPT, BookType.EBOOK):
            raise BusinessRuleError("رزرو عادی برای کتاب خطی یا الکترونیکی مجاز نیست.")

        rules = self.repo.get_rules()
        res = Reservation(
            id=new_id("res"),
            member_id=target_member_id,
            book_id=book_id,
            volume_number=volume_number,
            fee_paid=rules.reservation_fee,
        )
        self.repo.save_reservation(res)

        fin = FinancialRecord(
            id=new_id("fin"),
            member_id=target_member_id,
            record_type=FinanceType.RESERVATION,
            amount=rules.reservation_fee,
            is_paid=False,
            reference_id=res.id,
            description=f"هزینه رزرو کتاب '{book.title}'",
            recorded_by=actor.id,
        )
        self.repo.save_financial_record(fin)
        return res, fin

    # =========================================================================
    # ۶. گردش‌کار کتاب‌های خطی و نایاب (صف انتظار، مجوز و نوبت سالن مخصوص)
    # =========================================================================
    @require_roles(Role.MEMBER, Role.LIBRARIAN, Role.MANAGER)
    def request_manuscript(
        self,
        actor: User,
        book_id: str,
        member_id: str | None = None,
        notes: str = "",
    ) -> ManuscriptRequest:
        """ثبت درخواست مطالعه کتاب خطی در صف انتظار."""
        target_member_id = self._resolve_target_member_id(actor, member_id)
        self._assert_member_allowed(target_member_id)
        book = self.repo.get_book(book_id)
        if book is None:
            raise NotFoundError("کتاب خطی یافت نشد.")
        if book.book_type != BookType.MANUSCRIPT:
            raise BusinessRuleError("این کتاب جزو نسخ خطی نیست.")

        existing_queue = [
            mr for mr in self.repo.list_manuscript_requests()
            if mr.book_id == book_id
            and mr.status in (ManuscriptStatus.WAITING_QUEUE, ManuscriptStatus.APPROVED, ManuscriptStatus.SCHEDULED)
        ]
        if any(mr.member_id == target_member_id for mr in existing_queue):
            raise BusinessRuleError("شما قبلاً در صف انتظار این کتاب خطی ثبت‌نام کرده‌اید.")

        clean_notes = sanitize_safe_text(notes, "توضیحات درخواست خطی", max_len=500, required=False)
        req = ManuscriptRequest(
            id=new_id("ms"),
            member_id=target_member_id,
            book_id=book_id,
            queue_position=len(existing_queue) + 1,
            status=ManuscriptStatus.WAITING_QUEUE,
            notes=clean_notes,
        )
        return self.repo.save_manuscript_request(req)

    @require_roles(Role.LIBRARIAN, Role.MANAGER)
    def approve_and_schedule_manuscript(
        self,
        actor: User,
        request_id: str,
        appointment_date: str,
        appointment_slot: str,
        reading_hall: str = "سالن مطالعه نسخ خطی (طبقه ۲)",
    ) -> ManuscriptRequest:
        """صدور مجوز و تعیین وقت قبلی برای مطالعه کتاب خطی در سالن مخصوص."""
        req = self.repo.get_manuscript_request(request_id)
        if req is None:
            raise NotFoundError("درخواست کتاب خطی یافت نشد.")
        if req.status not in (ManuscriptStatus.WAITING_QUEUE, ManuscriptStatus.APPROVED):
            raise BusinessRuleError("این درخواست در وضعیت قابل زمان‌بندی نیست.")
        clean_date = validate_date_str(appointment_date, "تاریخ نوبت سالن")
        clean_slot = validate_time_slot(appointment_slot)
        clean_hall = sanitize_safe_text(reading_hall or req.reading_hall, "نام سالن مطالعه", max_len=120, required=True)

        req.status = ManuscriptStatus.SCHEDULED
        req.permission_code = f"PERM-{req.id[-6:].upper()}"
        req.appointment_date = clean_date
        req.appointment_slot = clean_slot
        req.reading_hall = clean_hall
        req.approved_by = actor.id
        return self.repo.save_manuscript_request(req)

    @require_roles(Role.LIBRARIAN, Role.MANAGER)
    def complete_manuscript_visit(
        self,
        actor: User,
        request_id: str,
        damage_level: DamageLevel = DamageLevel.NONE,
    ) -> tuple[ManuscriptRequest, FinancialRecord | None]:
        """پایان مطالعه نسخه خطی و ثبت خسارت جداگانه در صورت بروز آسیب."""
        req = self.repo.get_manuscript_request(request_id)
        if req is None:
            raise NotFoundError("درخواست کتاب خطی یافت نشد.")
        if req.status != ManuscriptStatus.SCHEDULED:
            raise BusinessRuleError("فقط درخواست‌های زمان‌بندی‌شده قابل تکمیل هستند.")

        req.status = ManuscriptStatus.COMPLETED
        self.repo.save_manuscript_request(req)

        fin_record: FinancialRecord | None = None
        if damage_level != DamageLevel.NONE:
            book = self.repo.get_book(req.book_id)
            if book is None:
                raise NotFoundError("کتاب خطی یافت نشد.")
            fee = self.calculate_damage_fee(book, damage_level)
            fin_record = FinancialRecord(
                id=new_id("fin"),
                member_id=req.member_id,
                record_type=FinanceType.MANUSCRIPT_DAMAGE_FEE,
                amount=fee,
                is_paid=False,
                reference_id=req.id,
                description=f"خسارت نسخه خطی/نایاب ({damage_level.value}) - کتاب '{book.title}'",
                recorded_by=actor.id,
            )
            self.repo.save_financial_record(fin_record)
            member_obj = self.repo.get_member(req.member_id)
            if member_obj is not None:
                member_obj.violation_count += 2
                self.repo.save_member(member_obj)
                self.evaluate_member_restrictions(member_obj.id)
        return req, fin_record

    def list_manuscript_requests(self, actor: User) -> list[ManuscriptRequest]:
        """فهرست درخواست‌های کتاب خطی (عضو فقط درخواست‌های خودش را می‌بیند)."""
        items = self.repo.list_manuscript_requests()
        if actor.role == Role.MEMBER:
            return [x for x in items if x.member_id == actor.member_id]
        return items

    # =========================================================================
    # ۷. کتاب‌های الکترونیکی (فقط‌خواندنی در وب + شبیه‌سازی پرینت حداکثر ۱۵ صفحه)
    # =========================================================================
    def read_ebook(self, book_id: str) -> dict[str, object]:
        """دریافت محتوای فقط‌خواندنی کتاب الکترونیکی."""
        book = self.repo.get_book(book_id)
        if book is None:
            raise NotFoundError("کتاب یافت نشد.")
        if book.book_type != BookType.EBOOK:
            raise BusinessRuleError("این کتاب از نوع الکترونیکی نیست.")
        return {
            "book_id": book.id,
            "title": book.title,
            "author": book.author,
            "total_pages": len(book.ebook_pages),
            "pages": book.ebook_pages,
            "max_print_pages_per_visit": self.repo.get_rules().ebook_max_print_pages_per_visit,
        }

    def simulate_ebook_print(
        self,
        actor: User,
        book_id: str,
        visit_session_id: str,
        page_selection: str,
    ) -> dict[str, object]:
        """شبیه‌سازی پرینت کتاب الکترونیکی (حداکثر ۱۵ صفحه در هر مراجعه؛ پراکنده یا پشت‌سرهم)."""
        book = self.repo.get_book(book_id)
        if book is None:
            raise NotFoundError("کتاب الکترونیکی یافت نشد.")
        if book.book_type != BookType.EBOOK:
            raise BusinessRuleError("این کتاب الکترونیکی نیست.")
        if not visit_session_id.strip():
            raise ValidationError("شناسه مراجعه (visit_session_id) الزامی است.")

        total_pages = len(book.ebook_pages)
        try:
            requested_pages = parse_page_selection(page_selection, total_pages)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        if not requested_pages:
            raise ValidationError("حداقل یک صفحه برای پرینت انتخاب کنید.")

        max_allowed = self.repo.get_rules().ebook_max_print_pages_per_visit
        already_printed: set[int] = set()
        for log in self.repo.list_ebook_print_logs():
            if (
                log.user_id == actor.id
                and log.book_id == book.id
                and log.visit_session_id == visit_session_id
            ):
                already_printed.update(log.pages)

        combined_pages = already_printed | set(requested_pages)
        if len(combined_pages) > max_allowed:
            remaining = max(0, max_allowed - len(already_printed))
            raise BusinessRuleError(
                f"سقف مجاز پرینت در هر مراجعه {max_allowed} صفحه است. "
                f"شما تاکنون {len(already_printed)} صفحه پرینت گرفته‌اید و فقط {remaining} صفحه باقی مانده است."
            )

        log = EbookPrintLog(
            id=new_id("prn"),
            user_id=actor.id,
            book_id=book.id,
            visit_session_id=visit_session_id,
            pages=requested_pages,
        )
        self.repo.save_ebook_print_log(log)

        return {
            "log_id": log.id,
            "printed_pages": requested_pages,
            "total_printed_this_visit": len(combined_pages),
            "remaining_pages_this_visit": max_allowed - len(combined_pages),
            "contents": [
                {"page": p, "text": book.ebook_pages[p - 1]} for p in requested_pages
            ],
        }

    # =========================================================================
    # ۸. امور مالی
    # =========================================================================
    @require_roles(Role.FINANCE, Role.MANAGER)
    def mark_financial_record_paid(self, actor: User, record_id: str) -> FinancialRecord:
        """ثبت تسویه و پرداخت یک پرونده مالی (جلوگیری از تسویه مجدد رکورد پرداخت‌شده)."""
        rec = self.repo.get_financial_record(record_id)
        if rec is None:
            raise NotFoundError("پرونده مالی یافت نشد.")
        if rec.is_paid:
            raise BusinessRuleError("این پرونده مالی قبلاً تسویه و پرداخت شده است.")
        rec.is_paid = True
        rec.paid_at = utc_now_iso()
        saved = self.repo.save_financial_record(rec)
        # ارزیابی خودکار رفع محدودیت در صورت تسویه بدهی
        if self.repo.get_member(rec.member_id) is not None:
            self.evaluate_member_restrictions(rec.member_id)
        return saved

    @require_roles(Role.FINANCE, Role.MANAGER)
    def create_manual_financial_record(
        self,
        actor: User,
        member_id: str,
        record_type: FinanceType,
        amount: float,
        description: str,
        is_paid: bool = False,
    ) -> FinancialRecord:
        """ثبت دستی تراکنش مالی توسط امور مالی یا مدیر."""
        if self.repo.get_member(member_id) is None:
            raise NotFoundError("عضو یافت نشد.")
        clean_amount = validate_non_negative_float(amount, "مبلغ تراکنش")
        if clean_amount <= 0:
            raise ValidationError("مبلغ باید بزرگ‌تر از صفر باشد.")
        clean_desc = sanitize_safe_text(description, "توضیحات مالی", max_len=300, required=True)
        rec = FinancialRecord(
            id=new_id("fin"),
            member_id=member_id,
            record_type=record_type,
            amount=clean_amount,
            is_paid=is_paid,
            paid_at=utc_now_iso() if is_paid else None,
            description=clean_desc,
            recorded_by=actor.id,
        )
        return self.repo.save_financial_record(rec)

    # =========================================================================
    # ۹. جستجوی تکی و ترکیبی (اعضا، کل کتاب‌ها، کتاب‌های موجود، امانت‌ها، پرونده مالی)
    # =========================================================================
    @staticmethod
    def _contains(haystack: str, needle: str | None) -> bool:
        if not needle:
            return True
        return needle.strip().lower() in (haystack or "").lower()

    def search_members(
        self,
        actor: User,
        query: str | None = None,
        full_name: str | None = None,
        member_code: str | None = None,
        national_id: str | None = None,
        phone: str | None = None,
        is_active: bool | None = None,
    ) -> list[Member]:
        """جستجوی تکی و ترکیبی در لیست اعضا."""
        if actor.role not in (Role.LIBRARIAN, Role.FINANCE, Role.MANAGER):
            return [m for m in self.repo.list_members() if m.id == actor.member_id]

        def _gen() -> Iterator[Member]:
            for m in self.repo.list_members():
                if query:
                    q = query.strip().lower()
                    blob = f"{m.member_code} {m.full_name} {m.national_id} {m.phone} {m.email}".lower()
                    if q not in blob:
                        continue
                if not self._contains(m.full_name, full_name):
                    continue
                if not self._contains(m.member_code, member_code):
                    continue
                if not self._contains(m.national_id, national_id):
                    continue
                if not self._contains(m.phone, phone):
                    continue
                if is_active is not None and m.is_active != is_active:
                    continue
                yield m

        return list(_gen())

    def search_books(
        self,
        query: str | None = None,
        title: str | None = None,
        author: str | None = None,
        category: str | None = None,
        isbn: str | None = None,
        book_type: str | None = None,
        only_available: bool = False,
        min_year: int | None = None,
        max_year: int | None = None,
    ) -> list[Book]:
        """جستجوی تکی و ترکیبی در کتاب‌ها (همه کتاب‌ها یا فقط کتاب‌های موجود)."""

        def _gen() -> Iterator[Book]:
            for b in self.repo.list_books():
                if only_available and not b.is_available:
                    continue
                if query:
                    q = query.strip().lower()
                    blob = f"{b.title} {b.author} {b.isbn} {b.category} {b.publisher} {b.description}".lower()
                    if q not in blob:
                        continue
                if not self._contains(b.title, title):
                    continue
                if not self._contains(b.author, author):
                    continue
                if not self._contains(b.category, category):
                    continue
                if not self._contains(b.isbn, isbn):
                    continue
                if book_type and b.book_type.value != book_type:
                    continue
                if min_year is not None and b.year < min_year:
                    continue
                if max_year is not None and b.year > max_year:
                    continue
                yield b

        return list(_gen())

    def search_available_books(self, **kwargs: object) -> list[Book]:
        """جستجوی تکی و ترکیبی صرفاً در میان کتاب‌های موجود."""
        kwargs["only_available"] = True
        return self.search_books(**kwargs)  # type: ignore[arg-type]

    def search_loans(
        self,
        actor: User,
        query: str | None = None,
        member_id: str | None = None,
        book_id: str | None = None,
        status: str | None = None,
        volume_number: int | None = None,
    ) -> list[Loan]:
        """جستجوی تکی و ترکیبی در کتاب‌های امانت‌رفته."""
        members_map = {m.id: m for m in self.repo.list_members()}
        books_map = {b.id: b for b in self.repo.list_books()}

        def _gen() -> Iterator[Loan]:
            for l in self.repo.list_loans():
                if actor.role == Role.MEMBER and l.member_id != actor.member_id:
                    continue
                if member_id and l.member_id != member_id:
                    continue
                if book_id and l.book_id != book_id:
                    continue
                if status and l.status.value != status:
                    continue
                if volume_number is not None and l.volume_number != volume_number:
                    continue
                if query:
                    m = members_map.get(l.member_id)
                    b = books_map.get(l.book_id)
                    blob = (
                        f"{l.id} {l.member_id} {l.book_id} "
                        f"{m.full_name if m else ''} {b.title if b else ''}"
                    ).lower()
                    if query.strip().lower() not in blob:
                        continue
                yield l

        return list(_gen())

    def search_financial_records(
        self,
        actor: User,
        query: str | None = None,
        member_id: str | None = None,
        record_type: str | None = None,
        is_paid: bool | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
    ) -> list[FinancialRecord]:
        """جستجوی تکی و ترکیبی در پرونده‌های مالی."""
        members_map = {m.id: m for m in self.repo.list_members()}

        def _gen() -> Iterator[FinancialRecord]:
            for fr in self.repo.list_financial_records():
                if actor.role == Role.MEMBER and fr.member_id != actor.member_id:
                    continue
                if member_id and fr.member_id != member_id:
                    continue
                if record_type and fr.record_type.value != record_type:
                    continue
                if is_paid is not None and fr.is_paid != is_paid:
                    continue
                if min_amount is not None and fr.amount < min_amount:
                    continue
                if max_amount is not None and fr.amount > max_amount:
                    continue
                if query:
                    m = members_map.get(fr.member_id)
                    blob = f"{fr.id} {fr.description} {fr.record_type.value} {m.full_name if m else ''}".lower()
                    if query.strip().lower() not in blob:
                        continue
                yield fr

        return list(_gen())

    # =========================================================================
    # ۱۰. داشبورد آماری مدیر کتابخانه
    # =========================================================================
    @require_roles(Role.MANAGER)
    def get_dashboard_stats(self, actor: User) -> dict[str, object]:
        """محاسبه شاخص‌های آماری کامل برای داشبورد مدیر در Tkinter و Web."""
        books = self.repo.list_books()
        members = self.repo.list_members()
        loans = self.repo.list_loans()
        finances = self.repo.list_financial_records()
        manuscripts = self.repo.list_manuscript_requests()
        prints = self.repo.list_ebook_print_logs()

        physical_books = [b for b in books if b.book_type != BookType.EBOOK]
        books_by_type = Counter(b.book_type.value for b in books)
        books_by_category = Counter(b.category for b in books)
        revenue_by_type: dict[str, float] = {}
        for ft in FinanceType:
            revenue_by_type[ft.value] = round(
                sum(f.amount for f in finances if f.record_type == ft), 2
            )

        now = datetime.now(timezone.utc)
        overdue_count = 0
        for l in loans:
            if l.status == LoanStatus.ACTIVE and l.due_date:
                try:
                    due_dt = datetime.strptime(l.due_date, "%Y-%m-%dT%H:%M:%S").replace(
                        tzinfo=timezone.utc
                    )
                    if now > due_dt:
                        overdue_count += 1
                except ValueError:
                    pass

        return {
            "storage_backend": self.repo.storage_name,
            "total_titles": len(books),
            "total_physical_copies": sum(b.total_copies for b in physical_books),
            "available_physical_copies": sum(b.available_copies for b in physical_books),
            "books_by_type": dict(books_by_type),
            "books_by_category": dict(books_by_category),
            "total_members": len(members),
            "active_members": sum(1 for m in members if m.status == MemberStatus.ACTIVE and m.is_active),
            "restricted_members": sum(1 for m in members if m.status == MemberStatus.RESTRICTED),
            "blocked_members": sum(1 for m in members if m.status == MemberStatus.BLOCKED or not m.is_active),
            "member_statuses": [
                {
                    "id": m.id,
                    "member_code": m.member_code,
                    "full_name": m.full_name,
                    "status": m.status.value,
                    "is_auto_restricted": m.is_auto_restricted,
                    "restriction_reason": m.restriction_reason,
                    "violation_count": m.violation_count,
                    "membership_expires_at": m.membership_expires_at,
                }
                for m in members
            ],
            "active_loans": sum(1 for l in loans if l.status == LoanStatus.ACTIVE),
            "returned_loans": sum(1 for l in loans if l.status == LoanStatus.RETURNED),
            "overdue_loans": overdue_count,
            "manuscript_waiting": sum(
                1 for mr in manuscripts if mr.status == ManuscriptStatus.WAITING_QUEUE
            ),
            "manuscript_scheduled": sum(
                1 for mr in manuscripts if mr.status == ManuscriptStatus.SCHEDULED
            ),
            "total_paid_revenue": round(sum(f.amount for f in finances if f.is_paid), 2),
            "total_unpaid_dues": round(sum(f.amount for f in finances if not f.is_paid), 2),
            "revenue_by_type": revenue_by_type,
            "ebook_print_requests": len(prints),
            "ebook_total_printed_pages": sum(len(p.pages) for p in prints),
        }

    # =========================================================================
    # ۱۱. گزارش‌گیری و خروجی اکسل (.xls) و CSV بدون کتابخانه خارجی
    # =========================================================================
    @require_roles(Role.LIBRARIAN, Role.FINANCE, Role.MANAGER)
    @audit_action("export_report")
    def export_report(
        self,
        actor: User,
        report_type: str,
        fmt: str = "xls",
    ) -> tuple[str, str, bytes]:
        """تولید گزارش اکسل یا CSV برای کتاب‌ها، اعضا، امانت‌ها و امور مالی با match/case."""
        match report_type.strip().lower():
            case "books":
                sheet_name = "گزارش کتاب‌ها"
                headers = ["شناسه", "شابک", "عنوان", "نویسنده", "موضوع", "نوع", "موجود", "کل", "قیمت"]
                rows = [
                    [b.id, b.isbn, b.title, b.author, b.category, b.book_type.value, b.available_copies, b.total_copies, b.price]
                    for b in self.repo.list_books()
                ]
            case "members":
                sheet_name = "گزارش اعضا"
                headers = ["شناسه", "کد عضویت", "نام کامل", "کدملی", "تلفن", "وضعیت", "تخلفات", "اعتبار تا"]
                rows = [
                    [m.id, m.member_code, m.full_name, m.national_id, m.phone, m.status.value, m.violation_count, m.membership_expires_at[:10]]
                    for m in self.repo.list_members()
                ]
            case "loans":
                sheet_name = "گزارش امانت‌ها"
                headers = ["شناسه امانت", "عضو", "کتاب", "جلد", "وضعیت", "تاریخ امانت", "موعد", "جریمه تأخیر", "خسارت"]
                rows = [
                    [l.id, l.member_id, l.book_id, l.volume_number or "-", l.status.value, l.borrowed_at[:10], l.due_date[:10], l.late_fine, l.damage_fee]
                    for l in self.repo.list_loans()
                ]
            case "finance":
                sheet_name = "گزارش امور مالی"
                headers = ["شناسه", "عضو", "نوع تراکنش", "مبلغ", "وضعیت پرداخت", "تاریخ ثبت", "توضیحات"]
                rows = [
                    [f.id, f.member_id, f.record_type.value, f.amount, "پرداخت شده" if f.is_paid else "بدهکار", f.created_at[:10], f.description]
                    for f in self.repo.list_financial_records()
                ]
            case _:
                raise ValidationError("نوع گزارش نامعتبر است. گزینه‌ها: books, members, loans, finance")

        clean_fmt = fmt.strip().lower()
        if clean_fmt == "csv":
            return (
                f"library_{report_type}.csv",
                "text/csv; charset=utf-8",
                export_to_csv_bytes(headers, rows),
            )
        if clean_fmt == "xls":
            return (
                f"library_{report_type}.xls",
                "application/vnd.ms-excel; charset=utf-8",
                export_to_excel_xml_bytes(sheet_name, headers, rows),
            )
        raise ValidationError("فرمت گزارش نامعتبر است. گزینه‌های مجاز: xls, csv")
