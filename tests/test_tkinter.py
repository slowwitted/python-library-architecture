"""تست‌های خودکار ویجت‌های راست‌چین، MDI، فونت و پنجره‌های اپلیکیشن Tkinter."""

from __future__ import annotations

from pathlib import Path
import tempfile
import tkinter as tk
import unittest

from core import AuthService, LibraryService, create_repository
from tkinter_app.app import LibraryTkApp
from tkinter_app.rtl_widgets import RtlCheckbutton, RtlRadiobutton, UiPreferences, center_window


class TestTkinterApp(unittest.TestCase):
    """بررسی ساخت و عملکرد بدون خطای پنجره SDI/MDI و ویجت‌های راست‌چین Tkinter."""

    def test_rtl_widgets_and_mdi_windows(self) -> None:
        root = tk.Tk()
        root.withdraw()  # مخفی نگه‌داشتن پنجره در تست خودکار
        try:
            app = LibraryTkApp(root=root, auto_login_dialog=False)
            app.repo = create_repository("memory", seed=True)
            app.auth = AuthService(app.repo)
            app.service = LibraryService(app.repo)
            app.current_user = app.auth.login("manager", "123")

            # باز کردن چند پنجره MDI به‌صورت هم‌زمان
            app.open_books_mdi()
            app.open_loans_mdi()
            app.open_rules_mdi()
            app.open_dashboard_mdi()
            self.assertEqual(len(app.mdi.children_windows), 4)

            # تست چیدمان آبشاری و بستن همه پنجره‌ها
            app.mdi.cascade_windows()
            app.mdi.close_all()
            self.assertEqual(len(app.mdi.children_windows), 0)

            # تست چک‌باکس و رادیوباتن راست‌چین با Label مجزا
            bvar = tk.BooleanVar(value=False)
            chk = RtlCheckbutton(root, text="گزینه تستی", variable=bvar)
            chk._toggle(None)  # type: ignore[arg-type]
            self.assertTrue(bvar.get())

            svar = tk.StringVar(value="a")
            rad = RtlRadiobutton(root, text="گزینه ب", variable=svar, value="b")
            rad._select(None)  # type: ignore[arg-type]
            self.assertEqual(svar.get(), "b")

            # تست اعمال آیکون اختصاصی برنامه و حداقل اندازه پنجره اصلی
            self.assertTrue(hasattr(root, "_app_icon_handles"))
            self.assertEqual(root.minsize(), (920, 600))

            # تست مرکزچین شدن پنجره اصلی و دیالوگ ورود نسبت به صفحه نمایش
            cx, cy = center_window(root, 1180, 720)
            self.assertEqual(cx, max(0, (root.winfo_screenwidth() - 1180) // 2))
            self.assertEqual(cy, max(0, (root.winfo_screenheight() - 720) // 2))

            # تست ترتیب راست‌به‌چپ منو و بازشدن زیرمنو از راست به چپ پس از جابه‌جایی پنجره
            root.geometry("1180x720+220+140")
            root.update_idletasks()
            self.assertEqual(len(app.menubar.items), 6)
            xs = [btn.winfo_x() for _, btn, _ in app.menubar.items]
            # اولین آیتم (فایل) باید سمت راست‌تر از آیتم‌های بعدی باشد (نزولی از راست به چپ)
            self.assertEqual(xs, sorted(xs, reverse=True))

            _, file_btn, file_menu = app.menubar.items[0]
            px, py = app.menubar.compute_popup_position(file_btn, file_menu)
            right_edge = file_btn.winfo_rootx() + file_btn.winfo_width()
            menu_w = max(file_menu.winfo_reqwidth(), file_btn.winfo_width())
            self.assertEqual(px, max(0, right_edge - menu_w))
            self.assertEqual(py, file_btn.winfo_rooty() + file_btn.winfo_height())

            # تست ذخیره و بارگذاری فونت پیش‌فرض
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "prefs.json"
                prefs = UiPreferences(p)
                prefs.font_family = "Vazirmatn"
                prefs.font_size = 12
                prefs.save()
                reloaded = UiPreferences(p)
                self.assertEqual(reloaded.font_family, "Vazirmatn")
                self.assertEqual(reloaded.font_size, 12)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
