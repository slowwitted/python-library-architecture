"""تست‌های خروجی اکسل (.xls راست‌چین) و CSV بدون کتابخانه خارجی (با subTest)."""

from __future__ import annotations

import base64
import unittest

from core import AuthService, LibraryService, create_repository
from core.exceptions import AuthorizationError
from web.api import LibraryApiRouter


class TestReportExporter(unittest.TestCase):
    """بررسی تولید فایل اکسل XML و CSV برای هر ۴ گزارش در هسته و وب API."""

    def setUp(self) -> None:
        self.repo = create_repository("memory", seed=True)
        self.auth = AuthService(self.repo)
        self.svc = LibraryService(self.repo)
        self.manager = self.auth.login("manager", "123")
        self.member = self.auth.login("member", "123")

    def test_export_all_reports_in_xls_and_csv(self) -> None:
        for rep in ("books", "members", "loans", "finance"):
            with self.subTest(report=rep, fmt="xls"):
                fname, mime, raw = self.svc.export_report(self.manager, rep, "xls")
                self.assertEqual(fname, f"library_{rep}.xls")
                self.assertIn("ms-excel", mime)
                text = raw.decode("utf-8")
                self.assertIn('ss:RightToLeft="1"', text)
                self.assertIn("<Workbook", text)

            with self.subTest(report=rep, fmt="csv"):
                fname, mime, raw = self.svc.export_report(self.manager, rep, "csv")
                self.assertEqual(fname, f"library_{rep}.csv")
                self.assertIn("text/csv", mime)
                # بررسی وجود BOM در ابتدای CSV جهت نمایش صحیح فارسی در اکسل
                self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))

    def test_member_cannot_export_and_web_api_export_works(self) -> None:
        with self.assertRaises(AuthorizationError):
            self.svc.export_report(self.member, "books", "xls")

        router = LibraryApiRouter(default_storage="memory")
        _, login_d = router.handle(
            "POST", "/api/login", {"username": "manager", "password": "123", "storage": "memory"}
        )
        st, res = router.handle(
            "GET",
            "/api/reports/export",
            query={"report": "books", "format": "xls"},
            token=login_d["token"],
        )
        self.assertEqual(st, 200)
        decoded = base64.b64decode(res["content_base64"]).decode("utf-8")
        self.assertIn("کلیدر", decoded)
        self.assertIn('ss:RightToLeft="1"', decoded)


if __name__ == "__main__":
    unittest.main()
