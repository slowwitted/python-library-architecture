"""تست‌های خودکار رابط کاربری ترمینال (CLI انگلیسی)."""

from __future__ import annotations

import unittest

from terminal.app import TerminalLibraryApp


class TestTerminalApp(unittest.TestCase):
    """شبیه‌سازی تعامل کامل کاربر در ترمینال (ورود، لیست، آمار و خروج)."""

    def test_manager_login_list_stats_and_exit(self) -> None:
        inputs = iter(["manager", "123", "1", "11", "0"])
        outputs: list[str] = []

        app = TerminalLibraryApp(
            input_fn=lambda _: next(inputs),
            output_fn=outputs.append,
        )
        app.run(storage_choice="memory")

        joined = "\n".join(outputs)
        self.assertIn("[OK] Storage backend initialized: memory", joined)
        self.assertIn("[OK] Welcome, manager (Role: manager)", joined)
        self.assertIn("bk_001", joined)
        self.assertIn("--- Manager Statistics ---", joined)
        self.assertIn("Goodbye!", joined)


if __name__ == "__main__":
    unittest.main()
