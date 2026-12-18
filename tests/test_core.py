"""تست‌های جامع هسته کتابخانه روی هر سه موتور ذخیره‌سازی (Memory, JSON, SQLite)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from core import AuthService, LibraryService, create_repository
from core.exceptions import (
    AuthenticationError,
    AuthorizationError,
    BusinessRuleError,
    ValidationError,
)
from core.models.entities import BookType, DamageLevel, FinanceType, ManuscriptStatus


class TestCoreLibrary(unittest.TestCase):
    """بررسی کامل منطق کسب‌وکار و مخازن داده در لایه core."""

    def _make_stack(self, storage_type: str, tmpdir: str | None = None):
        path = None
        if storage_type == "json" and tmpdir:
            path = Path(tmpdir) / "lib.json"
        elif storage_type == "sqlite" and tmpdir:
            path = Path(tmpdir) / "lib.db"
        repo = create_repository(storage_type, path=path, seed=True)
        return repo, AuthService(repo), LibraryService(repo)

    def test_auth_across_storages_and_sqlite_password_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Memory و JSON: کاربران هاردکدشده، بدون امکان تغییر رمز
            for st in ("memory", "json"):
                _, auth, _ = self._make_stack(st, tmp)
                mgr = auth.login("manager", "123")
                self.assertEqual(mgr.role.value, "manager")
                with self.assertRaises(AuthenticationError):
                    auth.login("manager", "wrong")
                with self.assertRaises(BusinessRuleError):
                    auth.change_password(mgr, "123", "newpass123")

            # SQLite: کاربران پیش‌فرض + قابلیت تغییر رمز عبور
            _, auth_sql, _ = self._make_stack("sqlite", tmp)
            mgr_sql = auth_sql.login("manager", "123")
            auth_sql.change_password(mgr_sql, "123", "secure456")
            with self.assertRaises(AuthenticationError):
                auth_sql.login("manager", "123")
            relogged = auth_sql.login("manager", "secure456")
            self.assertEqual(relogged.id, mgr_sql.id)

    def test_rbac_and_rules_management(self) -> None:
        _, auth, svc = self._make_stack("memory")
        member_u = auth.login("member", "123")
        manager_u = auth.login("manager", "123")

        with self.assertRaises(AuthorizationError):
            svc.update_rules(member_u, max_books_per_member=10)

        updated = svc.update_rules(
            manager_u,
            max_books_per_member=4,
            loan_duration_days=21,
            daily_late_fine=15000.0,
            manuscript_damage_base_fee=8000000.0,
        )
        self.assertEqual(updated.max_books_per_member, 4)
        self.assertEqual(updated.loan_duration_days, 21)
        self.assertEqual(updated.daily_late_fine, 15000.0)
        self.assertEqual(updated.manuscript_damage_base_fee, 8000000.0)

    def test_single_and_multi_volume_borrowing_policy(self) -> None:
        _, auth, svc = self._make_stack("memory")
        librarian = auth.login("librarian", "123")

        # عضو mem_002 فعلاً هیچ امانت فعالی ندارد
        # ۱) امانت کتاب تک‌جلدی: نسخه اول مجاز، نسخه دوم غیرمجاز
        svc.borrow_book(librarian, book_id="bk_002", member_id="mem_002")
        with self.assertRaises(BusinessRuleError):
            svc.borrow_book(librarian, book_id="bk_002", member_id="mem_002")

        # ۲) کتاب چندجلدی bk_003: جلد ۱، ۴ و ۱۲ مجاز هستند
        svc.borrow_book(librarian, book_id="bk_003", member_id="mem_002", volume_number=1)
        svc.borrow_book(librarian, book_id="bk_003", member_id="mem_002", volume_number=4)
        svc.borrow_book(librarian, book_id="bk_003", member_id="mem_002", volume_number=12)

        # اما گرفتن نسخه دوم از جلد ۳ (یا جلد ۴ که قبلاً گرفته) غیرمجاز است
        svc.borrow_book(librarian, book_id="bk_003", member_id="mem_002", volume_number=3)
        # اکنون سقف ۵ کتاب پر شده (bk_002 + جلدهای 1,4,12,3 = ۵ مورد)
        with self.assertRaises(BusinessRuleError):
            svc.borrow_book(librarian, book_id="bk_003", member_id="mem_002", volume_number=3)

        # برای عضو mem_003 تست مستقیم تکرار جلد ۳
        svc.borrow_book(librarian, book_id="bk_003", member_id="mem_003", volume_number=3)
        with self.assertRaises(BusinessRuleError):
            svc.borrow_book(librarian, book_id="bk_003", member_id="mem_003", volume_number=3)

    def test_return_late_fine_and_damage_fee(self) -> None:
        _, auth, svc = self._make_stack("memory")
        librarian = auth.login("librarian", "123")
        loan = svc.borrow_book(librarian, book_id="bk_002", member_id="mem_003")

        # تحویل با ۵ روز تأخیر و آسیب متوسط (۴۰٪ از ۶۵۰۰۰۰ = ۲۶۰۰۰۰)
        due_dt = datetime.strptime(loan.due_date, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        late_return = (due_dt + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%S")
        res = svc.return_book(
            librarian,
            loan_id=loan.id,
            damage_level=DamageLevel.MODERATE,
            return_time_iso=late_return,
        )
        self.assertEqual(res["overdue_days"], 5)
        self.assertEqual(res["late_fine"], 50000.0)
        self.assertEqual(res["damage_fee"], 260000.0)
        self.assertEqual(len(res["financial_records"]), 2)

    def test_manuscript_workflow_and_separate_damage_fee(self) -> None:
        _, auth, svc = self._make_stack("memory")
        member_u = auth.login("member", "123")
        librarian = auth.login("librarian", "123")

        # امانت عادی کتاب خطی ممنوع است
        with self.assertRaises(BusinessRuleError):
            svc.borrow_book(member_u, book_id="bk_004")

        # ثبت در صف انتظار
        req = svc.request_manuscript(member_u, book_id="bk_004", notes="پژوهش تاریخی")
        self.assertEqual(req.status, ManuscriptStatus.WAITING_QUEUE)
        self.assertEqual(req.queue_position, 2)  # چون mem_002 قبلاً در صف بود

        # صدور مجوز و تعیین وقت در سالن مخصوص
        scheduled = svc.approve_and_schedule_manuscript(
            librarian,
            request_id=req.id,
            appointment_date="1405-10-15",
            appointment_slot="10:00-12:00",
        )
        self.assertEqual(scheduled.status, ManuscriptStatus.SCHEDULED)
        self.assertIsNotNone(scheduled.permission_code)

        # اتمام مطالعه با آسیب جزئی (تعرفه پایه خطی + ضریب)
        completed, fin = svc.complete_manuscript_visit(
            librarian, request_id=req.id, damage_level=DamageLevel.MINOR
        )
        self.assertEqual(completed.status, ManuscriptStatus.COMPLETED)
        self.assertIsNotNone(fin)
        assert fin is not None
        self.assertEqual(fin.record_type, FinanceType.MANUSCRIPT_DAMAGE_FEE)
        self.assertGreater(fin.amount, 5000000.0)

    def test_ebook_readonly_and_15_page_print_simulation(self) -> None:
        _, auth, svc = self._make_stack("memory")
        member_u = auth.login("member", "123")

        ebook = svc.read_ebook("bk_005")
        self.assertEqual(ebook["total_pages"], 30)

        # پرینت ۱۰ صفحه (ترکیب پراکنده و پشت‌سرهم)
        r1 = svc.simulate_ebook_print(member_u, "bk_005", "visit_A", "1,3,5-12")
        self.assertEqual(r1["total_printed_this_visit"], 10)
        self.assertEqual(r1["remaining_pages_this_visit"], 5)

        # پرینت ۵ صفحه دیگر در همان مراجعه -> مجموع ۱۵ (مجاز)
        r2 = svc.simulate_ebook_print(member_u, "bk_005", "visit_A", "15-19")
        self.assertEqual(r2["total_printed_this_visit"], 15)
        self.assertEqual(r2["remaining_pages_this_visit"], 0)

        # صفحه ۱۶ام در همان مراجعه -> خطا
        with self.assertRaises(BusinessRuleError):
            svc.simulate_ebook_print(member_u, "bk_005", "visit_A", "20")

        # مراجعه جدید -> دوباره تا ۱۵ صفحه مجاز است
        r3 = svc.simulate_ebook_print(member_u, "bk_005", "visit_B", "1-15")
        self.assertEqual(r3["total_printed_this_visit"], 15)

        # صفحه خارج از محدوده
        with self.assertRaises(ValidationError):
            svc.simulate_ebook_print(member_u, "bk_005", "visit_C", "1-50")

    def test_single_and_combined_search_and_dashboard(self) -> None:
        _, auth, svc = self._make_stack("memory")
        manager = auth.login("manager", "123")

        # جستجوی تکی و ترکیبی کتاب‌ها و کتاب‌های موجود
        self.assertEqual(len(svc.search_books(query="کلیدر")), 1)
        self.assertEqual(
            len(svc.search_books(author="دورانت", book_type=BookType.MULTI_VOLUME.value)),
            1,
        )
        self.assertGreaterEqual(len(svc.search_available_books(category="تاریخ")), 1)

        # جستجوی اعضا، امانت‌ها و مالی
        self.assertEqual(len(svc.search_members(manager, full_name="علی", is_active=True)), 1)
        self.assertEqual(len(svc.search_loans(manager, status="active")), 1)
        self.assertEqual(len(svc.search_financial_records(manager, is_paid=False)), 1)

        # داشبورد آماری مدیر
        stats = svc.get_dashboard_stats(manager)
        self.assertEqual(stats["total_titles"], 5)
        self.assertEqual(stats["total_members"], 3)
        self.assertEqual(stats["active_loans"], 1)


if __name__ == "__main__":
    unittest.main()
