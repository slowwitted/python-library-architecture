"""تست‌های جامع محدودسازی و مسدودسازی اعضا (خودکار و دستی از داشبورد مدیریت)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import unittest

from core import AuthService, LibraryService, create_repository
from core.exceptions import AuthorizationError, BusinessRuleError
from core.models.entities import DamageLevel, FinanceType, MemberStatus
from web.api import LibraryApiRouter


class TestMemberRestrictions(unittest.TestCase):
    """بررسی محدودسازی خودکار (انقضا، بدهی، تأخیر، آسیب) و دستی توسط مدیر."""

    def setUp(self) -> None:
        self.repo = create_repository("memory", seed=True)
        self.auth = AuthService(self.repo)
        self.svc = LibraryService(self.repo)
        self.manager = self.auth.login("manager", "123")
        self.librarian = self.auth.login("librarian", "123")
        self.finance = self.auth.login("finance", "123")

    def test_auto_block_on_expired_membership_and_lift_on_renewal(self) -> None:
        mem = self.repo.get_member("mem_003")
        assert mem is not None
        # منقضی کردن تاریخ اعتبار عضویت سالانه
        mem.membership_expires_at = (
            datetime.now(timezone.utc) - timedelta(days=3)
        ).strftime("%Y-%m-%dT%H:%M:%S")
        self.repo.save_member(mem)

        # تلاش برای امانت باید به‌صورت خودکار مسدود شود
        with self.assertRaises(BusinessRuleError):
            self.svc.borrow_book(self.librarian, book_id="bk_002", member_id="mem_003")

        updated = self.repo.get_member("mem_003")
        assert updated is not None
        self.assertEqual(updated.status, MemberStatus.BLOCKED)
        self.assertTrue(updated.is_auto_restricted)
        self.assertIn("انقضای اعتبار", updated.restriction_reason)

        # تمدید سالانه باید مسدودیت خودکار را رفع کند
        renewed, _ = self.svc.renew_membership(self.finance, "mem_003", paid_immediately=True)
        self.assertEqual(renewed.status, MemberStatus.ACTIVE)
        loan = self.svc.borrow_book(self.librarian, book_id="bk_002", member_id="mem_003")
        self.assertIsNotNone(loan.id)

    def test_auto_block_on_severe_book_damage_and_unpaid_debt(self) -> None:
        # امانت و تحویل با آسیب شدید -> ثبت ۲ تخلف و مسدودسازی خودکار
        loan = self.svc.borrow_book(self.librarian, book_id="bk_002", member_id="mem_003")
        self.svc.return_book(self.librarian, loan_id=loan.id, damage_level=DamageLevel.SEVERE)

        mem = self.repo.get_member("mem_003")
        assert mem is not None
        self.assertEqual(mem.status, MemberStatus.BLOCKED)
        self.assertTrue(mem.is_auto_restricted)

        # همچنین عضو بدهکار بالای سقف (۵۰۰۰۰۰) محدود می‌شود و پس از تسویه آزاد می‌گردد
        rec = self.svc.create_manual_financial_record(
            self.finance,
            member_id="mem_002",
            record_type=FinanceType.LATE_FINE,
            amount=600000.0,
            description="بدهی تستی",
            is_paid=False,
        )
        self.svc.run_auto_restriction_audit(self.manager)
        m2 = self.repo.get_member("mem_002")
        assert m2 is not None
        self.assertEqual(m2.status, MemberStatus.RESTRICTED)
        with self.assertRaises(BusinessRuleError):
            self.svc.reserve_book(self.librarian, book_id="bk_002", member_id="mem_002")

        # تسویه بدهی -> رفع خودکار محدودیت
        self.svc.mark_financial_record_paid(self.finance, rec.id)
        # تلاش مجدد برای تسویه رکورد پرداخت‌شده باید خطا بدهد
        with self.assertRaises(BusinessRuleError):
            self.svc.mark_financial_record_paid(self.finance, rec.id)
        m2_after = self.repo.get_member("mem_002")
        assert m2_after is not None
        self.assertEqual(m2_after.status, MemberStatus.ACTIVE)

    def test_manual_restriction_from_manager_dashboard_and_web_api(self) -> None:
        # غیرمدیر اجازه مسدودسازی دستی ندارد
        with self.assertRaises(AuthorizationError):
            self.svc.set_member_restriction(
                self.librarian, "mem_002", MemberStatus.BLOCKED, "تخلف"
            )

        # مسدودسازی دستی توسط مدیر
        blocked = self.svc.set_member_restriction(
            self.manager, "mem_002", MemberStatus.BLOCKED, "تخلف انضباطی در سالن مطالعه"
        )
        self.assertEqual(blocked.status, MemberStatus.BLOCKED)
        self.assertFalse(blocked.is_auto_restricted)
        with self.assertRaises(BusinessRuleError):
            self.svc.request_manuscript(self.librarian, book_id="bk_004", member_id="mem_002")

        # تست API وب برای محدودسازی دستی و بررسی خودکار
        router = LibraryApiRouter(default_storage="memory")
        st, login_d = router.handle(
            "POST", "/api/login", {"username": "manager", "password": "123", "storage": "memory"}
        )
        self.assertEqual(st, 200)
        tok = login_d["token"]

        st, res = router.handle(
            "POST",
            "/api/members/restrict",
            {"member_id": "mem_003", "status": "restricted", "reason": "عدم رعایت قوانین"},
            token=tok,
        )
        self.assertEqual(st, 200)
        self.assertEqual(res["member"]["status"], "restricted")

        st, audit = router.handle("POST", "/api/members/auto-audit", {}, token=tok)
        self.assertEqual(st, 200)
        self.assertGreaterEqual(len(audit["items"]), 3)


if __name__ == "__main__":
    unittest.main()
