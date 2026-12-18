"""تست‌های یکپارچه وب API و سرور استاندارد پایتون (stdlib)."""

from __future__ import annotations

import json
import os
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from web.api import LibraryApiRouter
from web.server import create_stdlib_server


class TestWebServerAndApi(unittest.TestCase):
    """تست واقعی درخواست‌های HTTP علیه سرور وب پایتون."""

    @classmethod
    def setUpClass(cls) -> None:
        os.environ["LIBRARY_WEB_QUIET"] = "1"
        cls.router = LibraryApiRouter(default_storage="memory")
        cls.server = create_stdlib_server("127.0.0.1", 0, cls.router)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _req(self, method: str, path: str, body: dict | None = None, token: str | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Auth-Token"] = token
        req = Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_static_index_and_full_api_flow(self) -> None:
        # ۱) صفحه اصلی HTML خالص باید سرو شود
        with urlopen(f"{self.base_url}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn('dir="rtl"', html)
            self.assertIn("IndexedDB", html)

        # ۲) ورود مدیر با مخزن حافظه موقت
        st, login_data = self._req(
            "POST", "/api/login", {"username": "manager", "password": "123", "storage": "memory"}
        )
        self.assertEqual(st, 200)
        token = login_data["token"]

        # ۳) دریافت داشبورد آماری مدیر
        st, dash = self._req("GET", "/api/dashboard", token=token)
        self.assertEqual(st, 200)
        self.assertEqual(dash["stats"]["total_titles"], 5)

        # ۴) شبیه‌سازی پرینت ۱۵ صفحه کتاب الکترونیکی در وب
        st, prn = self._req(
            "POST",
            "/api/ebooks/print",
            {"book_id": "bk_005", "visit_session_id": "web_v1", "page_selection": "1,4,10-14"},
            token=token,
        )
        self.assertEqual(st, 200)
        self.assertEqual(prn["total_printed_this_visit"], 7)

        # ۵) رد ورودی نامعتبر عضو جدید (تست امنیتی در لایه وب)
        st, err = self._req(
            "POST",
            "/api/members",
            {"full_name": "Bad123", "national_id": "0011223344", "phone": "09121112233"},
            token=token,
        )
        self.assertEqual(st, 400)
        self.assertIn("error", err)


if __name__ == "__main__":
    unittest.main()
