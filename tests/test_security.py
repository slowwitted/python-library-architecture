"""تست‌های لایه امنیتی: Regex نام/کدملی/تلفن/ایمیل، ضد XSS و ضد SQL Injection."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from core import AuthService, LibraryService, create_repository
from core.exceptions import StorageError, ValidationError
from core.storage.sqlite_repo import SqliteRepository


class TestSecurityAndValidation(unittest.TestCase):
    """بررسی سخت‌گیرانه تمام کنترل‌های ورودی و امنیت کوئری‌های SQLite."""

    def setUp(self) -> None:
        self.repo = create_repository("memory", seed=True)
        self.auth = AuthService(self.repo)
        self.svc = LibraryService(self.repo)
        self.manager = self.auth.login("manager", "123")

    def test_person_name_alphabet_only(self) -> None:
        # نام معتبر فارسی با نیم‌فاصله و کدملی با صفر ابتدایی
        mem, _ = self.svc.register_member(
            self.manager,
            full_name="میثم رضایی‌نژاد",
            national_id="0098765432",
            phone="09129876543",
            email="meysam.test@example.com",
        )
        self.assertEqual(mem.national_id, "0098765432")
        self.assertIsInstance(mem.national_id, str)

        # نام شامل عدد یا کاراکتر مخرب باید رد شود
        for bad_name in ("علی123", "Ali!", "<script>alert(1)</script>", "'; DROP TABLE members; --"):
            with self.assertRaises(ValidationError):
                self.svc.register_member(
                    self.manager,
                    full_name=bad_name,
                    national_id="0044556677",
                    phone="09120001122",
                )

    def test_national_id_phone_email_regex(self) -> None:
        # کدملی نامعتبر (غیرمتنی یا غیر ۱۰ رقمی)
        with self.assertRaises(ValidationError):
            self.svc.register_member(self.manager, "سارا علوی", "12345", "09120001122")
        with self.assertRaises(ValidationError):
            self.svc.register_member(self.manager, "سارا علوی", 1234567890, "09120001122")  # type: ignore[arg-type]

        # تلفن نامعتبر
        with self.assertRaises(ValidationError):
            self.svc.register_member(self.manager, "سارا علوی", "0044556688", "abc-12345")

        # ایمیل نامعتبر
        with self.assertRaises(ValidationError):
            self.svc.register_member(
                self.manager, "سارا علوی", "0044556688", "09120001122", email="invalid-email@"
            )

    def test_xss_and_sqli_protection(self) -> None:
        # تزریق SQL در ورود باید توسط اعتبارسنجی نام کاربری مسدود شود
        with self.assertRaises(ValidationError):
            self.auth.login("admin' OR '1'='1", "123")

        # تزریق XSS در عنوان کتاب باید مسدود شود
        with self.assertRaises(ValidationError):
            self.svc.add_book(
                self.manager,
                isbn="978-600-222-333",
                title="<script>alert('xss')</script>",
                author="محمود کریمی",
                publisher="نشر",
                year=1403,
                category="عمومی",
            )

        # بررسی Whitelist نام جدول و پارامتری‌بودن کامل SQLite
        with tempfile.TemporaryDirectory() as tmp:
            sql_repo = SqliteRepository(Path(tmp) / "sec.db", seed=True)
            with self.assertRaises(StorageError):
                sql_repo._list_table("books; DROP TABLE users; --")
            # جدول کاربران همچنان سالم است
            self.assertGreaterEqual(len(sql_repo.list_users()), 4)


if __name__ == "__main__":
    unittest.main()
