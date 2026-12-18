"""اپلیکیشن دسکتاپ کتابخانه با Tkinter (ترکیب SDI و MDI، تمام راست‌چین، فونت/سایز و داشبورد آماری)."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from core import AuthService, LibraryService, create_repository
from core.exceptions import LibraryError
from core.models.entities import BookType, DamageLevel, MemberStatus, Role, User
from tkinter_app.rtl_widgets import (
    POPULAR_FONTS,
    MdiDesktop,
    RtlCheckbutton,
    RtlCombobox,
    RtlDataGrid,
    RtlMenuBar,
    RtlRadiobutton,
    UiPreferences,
    apply_app_icon,
    center_window,
    register_windows_app_id,
    rtl_text,
)


ROLE_FA = {
    Role.MEMBER: "کاربر / عضو",
    Role.LIBRARIAN: "متصدی کتابخانه",
    Role.FINANCE: "امور مالی",
    Role.MANAGER: "مدیر کتابخانه",
}

BOOK_TYPE_FA = {
    "standard": "عادی (تک‌جلدی)",
    "multi_volume": "چندجلدی",
    "manuscript": "خطی / نایاب",
    "ebook": "الکترونیکی (وب)",
}


class LibraryTkApp:
    """پنجره اصلی SDI با بوم کاری MDI برای مدیریت کامل کتابخانه."""

    def __init__(self, root: tk.Tk | None = None, auto_login_dialog: bool = True) -> None:
        # ثبت AppUserModelID پیش از ساخت tk.Tk جهت نمایش صحیح آیکون در تسکبار ویندوز
        register_windows_app_id()
        self.root = root or tk.Tk()
        self.root.title(rtl_text("سیستم جامع مدیریت کتابخانه (نسخه دسکتاپ SDI/MDI)"))
        apply_app_icon(self.root)
        self.root.minsize(920, 600)
        center_window(self.root, 1180, 720)

        self.prefs = UiPreferences()
        self.prefs.apply_to_root(self.root)

        self.repo = None
        self.auth: AuthService | None = None
        self.service: LibraryService | None = None
        self.current_user: User | None = None

        self._build_sdi_shell()
        if auto_login_dialog:
            self.root.after(100, self.open_login_dialog)

    # =========================================================================
    # پوسته SDI: نوار منو (Menu)، نوار ابزار سریع، بوم MDI و نوار وضعیت
    # =========================================================================
    def _build_sdi_shell(self) -> None:
        # نوار منوی اصلی کاملاً راست‌چین (چیدمان از راست به چپ و باز شدن منوها از راست به چپ)
        self.menubar = RtlMenuBar(self.root)

        menu_file = tk.Menu(self.menubar, tearoff=0)
        menu_file.add_command(label=rtl_text("ورود / تغییر مخزن داده"), command=self.open_login_dialog)
        menu_file.add_command(label=rtl_text("تغییر رمز عبور (SQLite)"), command=self.open_change_password_dialog)
        menu_file.add_separator()
        menu_file.add_command(label=rtl_text("خروج"), command=self.root.quit)
        self.menubar.add_cascade(label="فایل", menu=menu_file)

        menu_ops = tk.Menu(self.menubar, tearoff=0)
        menu_ops.add_command(label=rtl_text("مدیریت کتاب‌ها و موجودی"), command=self.open_books_mdi)
        menu_ops.add_command(label=rtl_text("امانت و تحویل کتاب"), command=self.open_loans_mdi)
        menu_ops.add_command(label=rtl_text("نسخ خطی و سالن مخصوص"), command=self.open_manuscripts_mdi)
        menu_ops.add_command(label=rtl_text("اعضا و ثبت‌نام"), command=self.open_members_mdi)
        menu_ops.add_command(label=rtl_text("امور مالی و جریمه‌ها"), command=self.open_finance_mdi)
        self.menubar.add_cascade(label="عملیات کتابخانه", menu=menu_ops)

        menu_search = tk.Menu(self.menubar, tearoff=0)
        menu_search.add_command(label=rtl_text("جستجوی تکی و ترکیبی"), command=self.open_search_mdi)
        self.menubar.add_cascade(label="جستجو", menu=menu_search)

        menu_mgr = tk.Menu(self.menubar, tearoff=0)
        menu_mgr.add_command(label=rtl_text("تنظیمات قوانین کتابخانه"), command=self.open_rules_mdi)
        menu_mgr.add_command(label=rtl_text("داشبورد آماری مدیر"), command=self.open_dashboard_mdi)
        menu_mgr.add_separator()
        menu_mgr.add_command(label=rtl_text("خروجی گزارش اکسل / CSV"), command=self.open_export_dialog)
        self.menubar.add_cascade(label="مدیریت", menu=menu_mgr)

        menu_win = tk.Menu(self.menubar, tearoff=0)
        menu_win.add_command(label=rtl_text("چیدمان آبشاری پنجره‌ها"), command=lambda: self.mdi.cascade_windows())
        menu_win.add_command(label=rtl_text("بستن همه پنجره‌ها"), command=lambda: self.mdi.close_all())
        self.menubar.add_cascade(label="پنجره‌ها (MDI)", menu=menu_win)

        menu_settings = tk.Menu(self.menubar, tearoff=0)
        menu_settings.add_command(label=rtl_text("تنظیم فونت و اندازه نمایش"), command=self.open_font_settings_dialog)
        menu_settings.add_command(label=rtl_text("درباره سیستم"), command=self._show_about)
        self.menubar.add_cascade(label="تنظیمات و راهنما", menu=menu_settings)

        # نوار ابزار SDI راست‌چین
        toolbar = ttk.Frame(self.root, padding=(8, 6))
        toolbar.pack(side="top", fill="x")
        buttons = [
            ("کتاب‌ها", self.open_books_mdi),
            ("امانت/تحویل", self.open_loans_mdi),
            ("نسخ خطی", self.open_manuscripts_mdi),
            ("جستجوی ترکیبی", self.open_search_mdi),
            ("اعضا", self.open_members_mdi),
            ("امور مالی", self.open_finance_mdi),
            ("قوانین (مدیر)", self.open_rules_mdi),
            ("داشبورد آماری", self.open_dashboard_mdi),
            ("فونت و نمایش", self.open_font_settings_dialog),
        ]
        for label, cmd in buttons:
            ttk.Button(toolbar, text=rtl_text(label), command=cmd).pack(side="right", padx=3)

        # بوم کاری MDI در مرکز
        self.mdi = MdiDesktop(self.root)
        self.mdi.pack(side="top", fill="both", expand=True)

        # نوار وضعیت پایین SDI
        self.status_var = tk.StringVar(value=rtl_text("لطفاً برای شروع وارد سیستم شوید..."))
        status_bar = ttk.Label(
            self.root, textvariable=self.status_var, anchor="e", justify="right", padding=(8, 4), relief="sunken"
        )
        status_bar.pack(side="bottom", fill="x")

    def _require_login(self) -> bool:
        if self.current_user is None or self.service is None:
            messagebox.showwarning(rtl_text("نیاز به ورود"), rtl_text("ابتدا وارد حساب کاربری خود شوید."))
            return False
        return True

    def _show_about(self) -> None:
        messagebox.showinfo(
            rtl_text("درباره سیستم"),
            rtl_text(
                "سیستم مدیریت کتابخانه (نسخه Tkinter SDI/MDI)\n"
                "متصل به هسته مشترک پایتون (Core)\n"
                "پشتیبانی از Memory / JSON / SQLite و راست‌چین کامل"
            ),
        )

    # =========================================================================
    # دیالوگ ورود SDI با انتخاب مخزن داده (Radiobutton راست‌چین با Label)
    # =========================================================================
    def open_login_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title(rtl_text("ورود به کتابخانه و انتخاب نوع ذخیره‌سازی"))
        apply_app_icon(dlg)
        dlg.minsize(420, 340)
        center_window(dlg, 460, 360)
        dlg.transient(self.root)
        dlg.grab_set()

        frame = ttk.Frame(dlg, padding=14)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text=rtl_text("انتخاب نوع ذخیره‌سازی:"), anchor="e").pack(fill="x", pady=(0, 4))
        storage_var = tk.StringVar(value="memory")
        rad_frame = ttk.Frame(frame)
        rad_frame.pack(fill="x", pady=(0, 10))
        for key, label in [
            ("memory", "حافظه موقت RAM (پیش‌فرض، کاربران هاردکدشده)"),
            ("json", "فایل JSON (کاربران هاردکدشده)"),
            ("sqlite", "پایگاه داده SQLite (کاربر پیش‌فرض + تغییر رمز)"),
        ]:
            RtlRadiobutton(rad_frame, text=label, variable=storage_var, value=key).pack(anchor="e", pady=2)

        ttk.Label(frame, text=rtl_text("نام کاربری (manager / librarian / finance / member):"), anchor="e").pack(
            fill="x"
        )
        user_ent = ttk.Entry(frame, justify="right")
        user_ent.insert(0, "manager")
        user_ent.pack(fill="x", pady=(2, 8))

        ttk.Label(frame, text=rtl_text("رمز عبور (پیش‌فرض: 123):"), anchor="e").pack(fill="x")
        pass_ent = ttk.Entry(frame, justify="right", show="*")
        pass_ent.insert(0, "123")
        pass_ent.pack(fill="x", pady=(2, 12))

        def do_login() -> None:
            try:
                self.repo = create_repository(storage_var.get())
                self.auth = AuthService(self.repo)
                self.service = LibraryService(self.repo)
                self.current_user = self.auth.login(user_ent.get(), pass_ent.get())
                self.mdi.close_all()
                self.status_var.set(
                    rtl_text(
                        f"کاربر فعال: {self.current_user.full_name} | "
                        f"نقش: {ROLE_FA[self.current_user.role]} | مخزن: {self.repo.storage_name.upper()}"
                    )
                )
                dlg.destroy()
                if self.current_user.role == Role.MANAGER:
                    self.open_dashboard_mdi()
                else:
                    self.open_books_mdi()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطای ورود"), rtl_text(exc.message), parent=dlg)

        ttk.Button(frame, text=rtl_text("ورود به سیستم"), command=do_login).pack(fill="x", pady=4)

    def open_change_password_dialog(self) -> None:
        if not self._require_login():
            return
        assert self.auth is not None and self.current_user is not None
        dlg = tk.Toplevel(self.root)
        dlg.title(rtl_text("تغییر رمز عبور"))
        dlg.minsize(340, 210)
        center_window(dlg, 360, 220)
        dlg.transient(self.root)
        frame = ttk.Frame(dlg, padding=12)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text=rtl_text("رمز عبور فعلی:"), anchor="e").pack(fill="x")
        old_e = ttk.Entry(frame, justify="right", show="*")
        old_e.pack(fill="x", pady=4)
        ttk.Label(frame, text=rtl_text("رمز عبور جدید:"), anchor="e").pack(fill="x")
        new_e = ttk.Entry(frame, justify="right", show="*")
        new_e.pack(fill="x", pady=4)

        def submit() -> None:
            try:
                assert self.auth is not None and self.current_user is not None
                self.auth.change_password(self.current_user, old_e.get(), new_e.get())
                messagebox.showinfo(rtl_text("موفق"), rtl_text("رمز عبور با موفقیت تغییر یافت."), parent=dlg)
                dlg.destroy()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message), parent=dlg)

        ttk.Button(frame, text=rtl_text("ذخیره رمز جدید"), command=submit).pack(fill="x", pady=10)

    # =========================================================================
    # تنظیمات فونت و سایز نمایش با ذخیره پیش‌فرض
    # =========================================================================
    def open_font_settings_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title(rtl_text("تنظیم فونت و اندازه نمایش"))
        dlg.minsize(380, 250)
        center_window(dlg, 400, 260)
        dlg.transient(self.root)
        frame = ttk.Frame(dlg, padding=14)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text=rtl_text("انتخاب فونت (فونت‌های مشهور):"), anchor="e").pack(fill="x")
        font_cb = RtlCombobox(frame, values=POPULAR_FONTS)
        font_cb.set(rtl_text(self.prefs.font_family))
        font_cb.pack(fill="x", pady=(2, 10))

        ttk.Label(frame, text=rtl_text("اندازه نوشتار (۸ تا ۲۰):"), anchor="e").pack(fill="x")
        size_var = tk.IntVar(value=self.prefs.font_size)
        spin = ttk.Spinbox(frame, from_=8, to=20, textvariable=size_var, justify="right")
        spin.pack(fill="x", pady=(2, 10))

        save_def_var = tk.BooleanVar(value=True)
        RtlCheckbutton(frame, text="ذخیره به‌عنوان فونت و اندازه پیش‌فرض", variable=save_def_var).pack(
            anchor="e", pady=6
        )

        def apply_font() -> None:
            self.prefs.font_family = font_cb.get_clean() or "IRANSans"
            self.prefs.font_size = int(size_var.get())
            self.prefs.apply_to_root(self.root)
            if save_def_var.get():
                self.prefs.save()
            messagebox.showinfo(rtl_text("اعمال شد"), rtl_text("تنظیمات فونت و نمایش اعمال گردید."), parent=dlg)
            dlg.destroy()

        ttk.Button(frame, text=rtl_text("اعمال تنظیمات"), command=apply_font).pack(fill="x", pady=8)

    # =========================================================================
    # پنجره‌های MDI
    # =========================================================================
    def open_books_mdi(self) -> None:
        if not self._require_login():
            return
        assert self.service is not None and self.current_user is not None
        win = self.mdi.open_window("مدیریت کتاب‌ها و موجودی", width=860, height=500)

        grid = RtlDataGrid(
            win.body,
            [
                ("id", "شناسه", 80),
                ("title", "عنوان کتاب", 210),
                ("author", "نویسنده", 130),
                ("category", "موضوع", 100),
                ("type", "نوع کتاب", 110),
                ("stock", "موجودی/کل", 90),
                ("price", "قیمت (تومان)", 100),
            ],
        )
        grid.pack(fill="both", expand=True)

        def refresh() -> None:
            assert self.service is not None
            rows = []
            for b in self.service.list_books():
                vol_s = (
                    f"{b.available_copies}/{b.total_copies} ({len(b.volumes)} جلد)"
                    if b.book_type == BookType.MULTI_VOLUME
                    else f"{b.available_copies}/{b.total_copies}"
                )
                rows.append(
                    {
                        "_iid": b.id,
                        "id": b.id,
                        "title": b.title,
                        "author": b.author,
                        "category": b.category,
                        "type": BOOK_TYPE_FA.get(b.book_type.value, b.book_type.value),
                        "stock": vol_s,
                        "price": f"{b.price:,.0f}",
                    }
                )
            grid.load_rows(rows)

        bar = ttk.Frame(win.body, padding=(0, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text=rtl_text("بروزرسانی"), command=refresh).pack(side="right", padx=4)
        if self.current_user.role in (Role.LIBRARIAN, Role.MANAGER):
            ttk.Button(bar, text=rtl_text("افزودن کتاب جدید"), command=lambda: self._add_book_dialog(refresh)).pack(
                side="right", padx=4
            )
        refresh()

    def _add_book_dialog(self, on_done) -> None:
        assert self.service is not None and self.current_user is not None
        dlg = tk.Toplevel(self.root)
        dlg.title(rtl_text("افزودن کتاب جدید"))
        dlg.minsize(400, 410)
        center_window(dlg, 430, 430)
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill="both", expand=True)

        fields: dict[str, ttk.Entry] = {}
        for key, lbl, default in [
            ("isbn", "شابک:", "978-600-999-100"),
            ("title", "عنوان:", ""),
            ("author", "نویسنده:", ""),
            ("publisher", "ناشر:", "نشر علمی"),
            ("year", "سال انتشار:", "1403"),
            ("category", "دسته‌بندی:", "عمومی"),
            ("price", "قیمت (تومان):", "400000"),
            ("copies", "تعداد نسخه (یا برای چندجلدی 1:2,2:3):", "2"),
        ]:
            ttk.Label(frm, text=rtl_text(lbl), anchor="e").pack(fill="x")
            e = ttk.Entry(frm, justify="right")
            e.insert(0, default)
            e.pack(fill="x", pady=2)
            fields[key] = e

        ttk.Label(frm, text=rtl_text("نوع کتاب:"), anchor="e").pack(fill="x")
        type_cb = RtlCombobox(frm, values=["standard", "multi_volume", "manuscript", "ebook"])
        type_cb.set(rtl_text("standard"))
        type_cb.pack(fill="x", pady=4)

        def save() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                btype = BookType(type_cb.get_clean())
                raw_c = fields["copies"].get().strip()
                volumes = None
                copies = 1
                if btype == BookType.MULTI_VOLUME:
                    volumes = {int(p.split(":")[0]): int(p.split(":")[1]) for p in raw_c.split(",") if ":" in p}
                else:
                    copies = int(raw_c)
                self.service.add_book(
                    self.current_user,
                    isbn=fields["isbn"].get(),
                    title=fields["title"].get(),
                    author=fields["author"].get(),
                    publisher=fields["publisher"].get(),
                    year=int(fields["year"].get()),
                    category=fields["category"].get(),
                    book_type=btype,
                    price=float(fields["price"].get()),
                    total_copies=copies,
                    volumes=volumes,
                )
                on_done()
                dlg.destroy()
            except (LibraryError, ValueError) as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(str(exc)), parent=dlg)

        ttk.Button(frm, text=rtl_text("ثبت کتاب"), command=save).pack(fill="x", pady=8)

    def open_loans_mdi(self) -> None:
        if not self._require_login():
            return
        assert self.service is not None and self.current_user is not None
        win = self.mdi.open_window("امانت‌دهی و تحویل کتاب", width=860, height=520)

        top = ttk.LabelFrame(win.body, text=rtl_text("ثبت امانت جدید"), padding=8)
        top.pack(fill="x", pady=(0, 8))

        ttk.Label(top, text=rtl_text("شناسه کتاب:"), anchor="e").pack(side="right", padx=4)
        book_e = ttk.Entry(top, justify="right", width=12)
        book_e.insert(0, "bk_003")
        book_e.pack(side="right", padx=4)

        ttk.Label(top, text=rtl_text("شناسه عضو:"), anchor="e").pack(side="right", padx=4)
        mem_e = ttk.Entry(top, justify="right", width=12)
        mem_e.insert(0, self.current_user.member_id or "mem_002")
        mem_e.pack(side="right", padx=4)

        ttk.Label(top, text=rtl_text("شماره جلد (چندجلدی):"), anchor="e").pack(side="right", padx=4)
        vol_e = ttk.Entry(top, justify="right", width=6)
        vol_e.pack(side="right", padx=4)

        grid = RtlDataGrid(
            win.body,
            [
                ("id", "شناسه امانت", 95),
                ("member_id", "عضو", 90),
                ("book_id", "کتاب", 90),
                ("vol", "جلد", 60),
                ("status", "وضعیت", 90),
                ("due", "موعد تحویل", 140),
                ("fines", "جریمه + خسارت", 120),
            ],
        )
        grid.pack(fill="both", expand=True)

        def refresh() -> None:
            assert self.service is not None and self.current_user is not None
            loans = self.service.search_loans(self.current_user)
            grid.load_rows(
                [
                    {
                        "_iid": l.id,
                        "id": l.id,
                        "member_id": l.member_id,
                        "book_id": l.book_id,
                        "vol": l.volume_number or "-",
                        "status": l.status.value,
                        "due": l.due_date[:10],
                        "fines": f"{l.late_fine + l.damage_fee:,.0f}",
                    }
                    for l in loans
                ]
            )

        def do_borrow() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                vol = int(vol_e.get().strip()) if vol_e.get().strip() else None
                self.service.borrow_book(
                    self.current_user,
                    book_id=book_e.get().strip(),
                    member_id=mem_e.get().strip() or None,
                    volume_number=vol,
                )
                messagebox.showinfo(rtl_text("موفق"), rtl_text("امانت با موفقیت ثبت شد."))
                refresh()
            except (LibraryError, ValueError) as exc:
                messagebox.showerror(rtl_text("خطای امانت"), rtl_text(str(exc)))

        ttk.Button(top, text=rtl_text("ثبت امانت"), command=do_borrow).pack(side="left", padx=4)

        bot = ttk.Frame(win.body, padding=(0, 6))
        bot.pack(fill="x")
        dmg_cb = RtlCombobox(bot, values=["none", "minor", "moderate", "severe", "lost"], width=12)
        dmg_cb.set(rtl_text("none"))
        dmg_cb.pack(side="right", padx=4)
        ttk.Label(bot, text=rtl_text("سطح آسیب هنگام تحویل:"), anchor="e").pack(side="right", padx=4)

        def do_return() -> None:
            lid = grid.get_selected_iid()
            if not lid:
                messagebox.showwarning(rtl_text("انتخاب ردیف"), rtl_text("یک رکورد امانت را از جدول انتخاب کنید."))
                return
            try:
                assert self.service is not None and self.current_user is not None
                res = self.service.return_book(self.current_user, lid, DamageLevel(dmg_cb.get_clean()))
                messagebox.showinfo(
                    rtl_text("تحویل انجام شد"),
                    rtl_text(f"جریمه تأخیر: {res['late_fine']:,.0f} | خسارت: {res['damage_fee']:,.0f}"),
                )
                refresh()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message))

        ttk.Button(bot, text=rtl_text("تحویل گرفتن کتاب انتخاب‌شده"), command=do_return).pack(side="left", padx=4)
        refresh()

    def open_manuscripts_mdi(self) -> None:
        if not self._require_login():
            return
        assert self.service is not None and self.current_user is not None
        win = self.mdi.open_window("نسخ خطی و نایاب (صف انتظار و سالن مخصوص)", width=820, height=460)

        grid = RtlDataGrid(
            win.body,
            [
                ("id", "شناسه", 90),
                ("member_id", "عضو", 90),
                ("book_id", "نسخه خطی", 90),
                ("pos", "نوبت صف", 70),
                ("status", "وضعیت", 110),
                ("perm", "کد مجوز", 110),
                ("appt", "وقت سالن", 160),
            ],
        )
        grid.pack(fill="both", expand=True)

        def refresh() -> None:
            assert self.service is not None and self.current_user is not None
            items = self.service.list_manuscript_requests(self.current_user)
            grid.load_rows(
                [
                    {
                        "_iid": r.id,
                        "id": r.id,
                        "member_id": r.member_id,
                        "book_id": r.book_id,
                        "pos": r.queue_position,
                        "status": r.status.value,
                        "perm": r.permission_code or "-",
                        "appt": f"{r.appointment_date or ''} {r.appointment_slot or ''}".strip() or "-",
                    }
                    for r in items
                ]
            )

        bar = ttk.Frame(win.body, padding=(0, 6))
        bar.pack(fill="x")

        def add_queue() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                mid = self.current_user.member_id or "mem_003"
                self.service.request_manuscript(self.current_user, "bk_004", member_id=mid, notes="درخواست مطالعه خطی")
                messagebox.showinfo(rtl_text("ثبت شد"), rtl_text("درخواست در صف انتظار ثبت شد."))
                refresh()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message))

        def approve_sel() -> None:
            rid = grid.get_selected_iid()
            if not rid:
                return
            try:
                assert self.service is not None and self.current_user is not None
                self.service.approve_and_schedule_manuscript(
                    self.current_user, rid, "1405-10-20", "10:00-12:00"
                )
                messagebox.showinfo(rtl_text("تأیید شد"), rtl_text("مجوز و وقت سالن مخصوص صادر شد."))
                refresh()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message))

        ttk.Button(bar, text=rtl_text("ثبت درخواست در صف انتظار"), command=add_queue).pack(side="right", padx=4)
        ttk.Button(bar, text=rtl_text("صدور مجوز و تعیین وقت (متصدی/مدیر)"), command=approve_sel).pack(
            side="right", padx=4
        )
        refresh()

    def open_members_mdi(self) -> None:
        if not self._require_login():
            return
        assert self.service is not None and self.current_user is not None
        win = self.mdi.open_window("مدیریت اعضا و ثبت‌نام", width=840, height=480)
        grid = RtlDataGrid(
            win.body,
            [
                ("id", "شناسه", 85),
                ("code", "کد عضویت", 95),
                ("name", "نام و نام خانوادگی", 160),
                ("nid", "کدملی", 105),
                ("phone", "تلفن", 105),
                ("status", "وضعیت", 85),
                ("exp", "اعتبار تا", 105),
            ],
        )
        grid.pack(fill="both", expand=True)

        status_fa = {"active": "فعال", "restricted": "محدودشده", "blocked": "مسدودشده"}

        def refresh() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                members = self.service.search_members(self.current_user)
                grid.load_rows(
                    [
                        {
                            "_iid": m.id,
                            "id": m.id,
                            "code": m.member_code,
                            "name": m.full_name,
                            "nid": m.national_id,
                            "phone": m.phone,
                            "status": status_fa.get(m.status.value, m.status.value),
                            "exp": m.membership_expires_at[:10],
                        }
                        for m in members
                    ]
                )
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message))

        def renew_selected() -> None:
            mid = grid.get_selected_iid()
            if not mid:
                messagebox.showwarning(rtl_text("انتخاب عضو"), rtl_text("ابتدا یک عضو را از جدول انتخاب کنید."))
                return
            try:
                assert self.service is not None and self.current_user is not None
                mem, fin = self.service.renew_membership(self.current_user, mid, paid_immediately=True)
                messagebox.showinfo(
                    rtl_text("تمدید انجام شد"),
                    rtl_text(f"اعتبار عضو '{mem.full_name}' تا {mem.membership_expires_at[:10]} تمدید شد (مبلغ: {fin.amount:,.0f} تومان)."),
                )
                refresh()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message))

        bar = ttk.Frame(win.body, padding=(0, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text=rtl_text("بروزرسانی"), command=refresh).pack(side="right", padx=4)
        if self.current_user.role in (Role.LIBRARIAN, Role.FINANCE, Role.MANAGER):
            ttk.Button(
                bar, text=rtl_text("ثبت‌نام عضو جدید"), command=lambda: self._register_member_dialog(refresh)
            ).pack(side="right", padx=4)
        if self.current_user.role in (Role.FINANCE, Role.MANAGER):
            ttk.Button(bar, text=rtl_text("تمدید سالانه عضو انتخاب‌شده"), command=renew_selected).pack(
                side="right", padx=4
            )
        refresh()

    def _register_member_dialog(self, on_done) -> None:
        assert self.service is not None and self.current_user is not None
        dlg = tk.Toplevel(self.root)
        dlg.title(rtl_text("ثبت‌نام عضو جدید"))
        apply_app_icon(dlg)
        dlg.minsize(400, 340)
        center_window(dlg, 430, 360)
        dlg.transient(self.root)
        dlg.grab_set()

        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)

        entries: dict[str, ttk.Entry] = {}
        for key, lbl in [
            ("full_name", "نام و نام خانوادگی (فقط حروف الفبا):"),
            ("national_id", "کدملی (۱۰ رقم متنی، مثال 0012345678):"),
            ("phone", "شماره تلفن (مثال 09121234567):"),
            ("email", "ایمیل (اختیاری):"),
        ]:
            ttk.Label(frm, text=rtl_text(lbl), anchor="e").pack(fill="x")
            e = ttk.Entry(frm, justify="right")
            e.pack(fill="x", pady=(2, 8))
            entries[key] = e

        paid_var = tk.BooleanVar(value=True)
        RtlCheckbutton(frm, text="پرداخت فوری هزینه ثبت‌نام", variable=paid_var).pack(anchor="e", pady=6)

        def submit() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                mem, fin = self.service.register_member(
                    self.current_user,
                    full_name=entries["full_name"].get(),
                    national_id=entries["national_id"].get(),
                    phone=entries["phone"].get(),
                    email=entries["email"].get(),
                    paid_immediately=paid_var.get(),
                )
                messagebox.showinfo(
                    rtl_text("ثبت‌نام موفق"),
                    rtl_text(f"عضو '{mem.full_name}' با کد {mem.member_code} ثبت شد (هزینه: {fin.amount:,.0f} تومان)."),
                    parent=dlg,
                )
                on_done()
                dlg.destroy()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطای ثبت‌نام"), rtl_text(exc.message), parent=dlg)

        ttk.Button(frm, text=rtl_text("ثبت عضو"), command=submit).pack(fill="x", pady=8)

    def open_finance_mdi(self) -> None:
        if not self._require_login():
            return
        win = self.mdi.open_window("امور مالی، هزینه‌ها و جریمه‌ها", width=820, height=460)
        grid = RtlDataGrid(
            win.body,
            [
                ("id", "شناسه", 90),
                ("member", "عضو", 90),
                ("type", "نوع تراکنش", 130),
                ("amount", "مبلغ (تومان)", 110),
                ("paid", "وضعیت پرداخت", 100),
                ("desc", "توضیحات", 240),
            ],
        )
        grid.pack(fill="both", expand=True)

        def refresh() -> None:
            assert self.service is not None and self.current_user is not None
            recs = self.service.search_financial_records(self.current_user)
            grid.load_rows(
                [
                    {
                        "_iid": r.id,
                        "id": r.id,
                        "member": r.member_id,
                        "type": r.record_type.value,
                        "amount": f"{r.amount:,.0f}",
                        "paid": "پرداخت شده" if r.is_paid else "بدهکار",
                        "desc": r.description,
                    }
                    for r in recs
                ]
            )

        bar = ttk.Frame(win.body, padding=(0, 6))
        bar.pack(fill="x")

        def pay_selected() -> None:
            fid = grid.get_selected_iid()
            if not fid:
                return
            try:
                assert self.service is not None and self.current_user is not None
                self.service.mark_financial_record_paid(self.current_user, fid)
                messagebox.showinfo(rtl_text("تسویه شد"), rtl_text("پرونده مالی با موفقیت تسویه شد."))
                refresh()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message))

        ttk.Button(bar, text=rtl_text("بروزرسانی"), command=refresh).pack(side="right", padx=4)
        ttk.Button(bar, text=rtl_text("تسویه رکورد انتخاب‌شده"), command=pay_selected).pack(side="right", padx=4)
        refresh()

    def open_search_mdi(self) -> None:
        if not self._require_login():
            return
        win = self.mdi.open_window("جستجوی تکی و ترکیبی جامع", width=860, height=500)

        ctrl = ttk.Frame(win.body, padding=4)
        ctrl.pack(fill="x")
        ttk.Label(ctrl, text=rtl_text("بخش جستجو:"), anchor="e").pack(side="right", padx=4)
        domain_cb = RtlCombobox(
            ctrl, values=["همه کتاب‌ها", "کتاب‌های موجود", "اعضا", "کتاب‌های امانت‌رفته", "پرونده مالی"], width=18
        )
        domain_cb.set(rtl_text("همه کتاب‌ها"))
        domain_cb.pack(side="right", padx=4)

        ttk.Label(ctrl, text=rtl_text("عبارت جستجو:"), anchor="e").pack(side="right", padx=4)
        q_ent = ttk.Entry(ctrl, justify="right", width=22)
        q_ent.pack(side="right", padx=4)

        ttk.Label(ctrl, text=rtl_text("فیلتر دوم (نویسنده/وضعیت/نوع):"), anchor="e").pack(side="right", padx=4)
        f2_ent = ttk.Entry(ctrl, justify="right", width=16)
        f2_ent.pack(side="right", padx=4)

        grid = RtlDataGrid(
            win.body,
            [
                ("c1", "شناسه", 90),
                ("c2", "عنوان / نام", 240),
                ("c3", "جزئیات ۱", 180),
                ("c4", "جزئیات ۲", 180),
            ],
        )
        grid.pack(fill="both", expand=True, pady=(6, 0))

        def do_search() -> None:
            assert self.service is not None and self.current_user is not None
            dom = domain_cb.get_clean()
            q = q_ent.get().strip() or None
            f2 = f2_ent.get().strip() or None
            rows = []
            if dom in ("همه کتاب‌ها", "کتاب‌های موجود"):
                res = (
                    self.service.search_available_books(query=q, author=f2)
                    if dom == "کتاب‌های موجود"
                    else self.service.search_books(query=q, author=f2)
                )
                rows = [{"c1": b.id, "c2": b.title, "c3": b.author, "c4": f"{b.available_copies}/{b.total_copies}"} for b in res]
            elif dom == "اعضا":
                res = self.service.search_members(self.current_user, query=q, member_code=f2)
                rows = [{"c1": m.id, "c2": m.full_name, "c3": m.member_code, "c4": m.phone} for m in res]
            elif dom == "کتاب‌های امانت‌رفته":
                res = self.service.search_loans(self.current_user, query=q, status=f2)
                rows = [{"c1": l.id, "c2": l.book_id, "c3": l.member_id, "c4": l.status.value} for l in res]
            else:
                res = self.service.search_financial_records(self.current_user, query=q, record_type=f2)
                rows = [{"c1": r.id, "c2": r.description, "c3": f"{r.amount:,.0f}", "c4": "تسویه" if r.is_paid else "بدهکار"} for r in res]
            grid.load_rows(rows)

        ttk.Button(ctrl, text=rtl_text("جستجو"), command=do_search).pack(side="left", padx=4)
        do_search()

    def open_rules_mdi(self) -> None:
        if not self._require_login():
            return
        assert self.service is not None and self.current_user is not None
        if self.current_user.role != Role.MANAGER:
            messagebox.showerror(rtl_text("عدم دسترسی"), rtl_text("تنظیم قوانین فقط برای مدیر کتابخانه مجاز است."))
            return
        win = self.mdi.open_window("مدیریت قوانین و تعرفه‌های کتابخانه", width=560, height=540)
        rules = self.service.get_rules()
        labels = [
            ("max_books_per_member", "سقف تعداد کتاب/جلد برای هر عضو:"),
            ("loan_duration_days", "مدت مجاز امانت (روز):"),
            ("registration_fee", "هزینه ثبت‌نام (تومان):"),
            ("daily_late_fine", "جریمه روزانه تأخیر (تومان):"),
            ("annual_renewal_fee", "هزینه تمدید سالانه (تومان):"),
            ("reservation_fee", "هزینه رزرو کتاب (تومان):"),
            ("damage_minor_percent", "درصد خسارت آسیب جزئی:"),
            ("damage_moderate_percent", "درصد خسارت آسیب متوسط:"),
            ("damage_severe_percent", "درصد خسارت آسیب شدید:"),
            ("damage_lost_percent", "درصد خسارت مفقودی:"),
            ("manuscript_damage_base_fee", "تعرفه پایه خسارت کتاب خطی/نایاب:"),
            ("manuscript_damage_multiplier", "ضریب خسارت کتاب خطی/نایاب:"),
        ]
        entries: dict[str, ttk.Entry] = {}
        for key, lbl in labels:
            row = ttk.Frame(win.body)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=rtl_text(lbl), anchor="e", width=32).pack(side="right", padx=4)
            e = ttk.Entry(row, justify="right")
            e.insert(0, str(getattr(rules, key)))
            e.pack(side="right", fill="x", expand=True)
            entries[key] = e

        def save_rules() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                payload = {k: ent.get().strip() for k, ent in entries.items()}
                self.service.update_rules(self.current_user, **payload)
                messagebox.showinfo(rtl_text("ذخیره شد"), rtl_text("قوانین کتابخانه با موفقیت به‌روزرسانی شد."))
            except (LibraryError, ValueError) as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(str(exc)))

        ttk.Button(win.body, text=rtl_text("ذخیره قوانین"), command=save_rules).pack(fill="x", pady=10)

    def open_dashboard_mdi(self) -> None:
        if not self._require_login():
            return
        assert self.service is not None and self.current_user is not None
        if self.current_user.role != Role.MANAGER:
            messagebox.showerror(rtl_text("عدم دسترسی"), rtl_text("داشبورد آماری فقط برای مدیر کتابخانه است."))
            return
        stats = self.service.get_dashboard_stats(self.current_user)
        win = self.mdi.open_window("داشبورد آماری و کنترل محدودیت اعضا (مدیر)", width=880, height=580)

        cards = ttk.Frame(win.body)
        cards.pack(fill="x", pady=(0, 8))
        kpis = [
            ("کل عناوین کتاب", stats["total_titles"]),
            ("اعضای فعال", f"{stats['active_members']} / {stats['total_members']}"),
            ("محدود / مسدود", f"{stats['restricted_members']} / {stats['blocked_members']}"),
            ("امانت‌های فعال", stats["active_loans"]),
            ("درآمد تسویه‌شده", f"{stats['total_paid_revenue']:,.0f}"),
        ]
        for title, val in kpis:
            card = ttk.LabelFrame(cards, text=rtl_text(title), padding=6)
            card.pack(side="right", fill="x", expand=True, padx=3)
            ttk.Label(card, text=rtl_text(str(val)), anchor="center").pack()

        # بخش مدیریت دستی و خودکار محدودیت/مسدودسازی اعضا در داشبورد مدیر
        rest_box = ttk.LabelFrame(win.body, text=rtl_text("محدودسازی و مسدودسازی اعضا (دستی و خودکار)"), padding=6)
        rest_box.pack(fill="x", pady=(0, 8))

        ctrl_row = ttk.Frame(rest_box)
        ctrl_row.pack(fill="x", pady=(0, 6))
        ttk.Label(ctrl_row, text=rtl_text("شناسه عضو:"), anchor="e").pack(side="right", padx=3)
        m_ent = ttk.Entry(ctrl_row, justify="right", width=11)
        m_ent.insert(0, "mem_002")
        m_ent.pack(side="right", padx=3)

        status_label_to_enum = {
            "محدودشده": MemberStatus.RESTRICTED,
            "مسدودشده": MemberStatus.BLOCKED,
            "فعال (رفع محدودیت)": MemberStatus.ACTIVE,
        }
        status_enum_to_label = {
            "active": "فعال",
            "restricted": "محدودشده",
            "blocked": "مسدودشده",
        }

        ttk.Label(ctrl_row, text=rtl_text("وضعیت:"), anchor="e").pack(side="right", padx=3)
        st_cb = RtlCombobox(ctrl_row, values=list(status_label_to_enum.keys()), width=17)
        st_cb.set(rtl_text("محدودشده"))
        st_cb.pack(side="right", padx=3)

        ttk.Label(ctrl_row, text=rtl_text("دلیل:"), anchor="e").pack(side="right", padx=3)
        rs_ent = ttk.Entry(ctrl_row, justify="right", width=22)
        rs_ent.insert(0, "تخلف یا آسیب به کتاب")
        rs_ent.pack(side="right", padx=3)

        m_grid = RtlDataGrid(
            rest_box,
            [
                ("id", "شناسه", 75),
                ("name", "نام عضو", 130),
                ("status", "وضعیت", 90),
                ("mode", "نوع", 80),
                ("reason", "دلیل محدودیت/مسدودی", 240),
            ],
        )
        m_grid.pack(fill="x", expand=False)
        m_grid.tree.configure(height=4)

        def refresh_member_grid() -> None:
            assert self.service is not None and self.current_user is not None
            fresh = self.service.get_dashboard_stats(self.current_user)
            m_grid.load_rows(
                [
                    {
                        "_iid": m["id"],
                        "id": m["id"],
                        "name": m["full_name"],
                        "status": status_enum_to_label.get(m["status"], m["status"]),
                        "mode": "خودکار" if m["is_auto_restricted"] else ("-" if m["status"] == "active" else "دستی"),
                        "reason": m["restriction_reason"] or "-",
                    }
                    for m in fresh["member_statuses"]  # type: ignore[union-attr]
                ]
            )

        def apply_manual() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                target_id = m_grid.get_selected_iid() or m_ent.get().strip()
                st = status_label_to_enum[st_cb.get_clean()]
                self.service.set_member_restriction(
                    self.current_user,
                    member_id=target_id,
                    status=st,
                    reason=rs_ent.get().strip(),
                    reset_violations=(st == MemberStatus.ACTIVE),
                )
                refresh_member_grid()
                messagebox.showinfo(rtl_text("انجام شد"), rtl_text("وضعیت محدودیت عضو به‌روزرسانی شد."))
            except (LibraryError, ValueError, KeyError) as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(str(exc)))

        def run_auto() -> None:
            assert self.service is not None and self.current_user is not None
            self.service.run_auto_restriction_audit(self.current_user)
            refresh_member_grid()
            messagebox.showinfo(rtl_text("بررسی خودکار"), rtl_text("بررسی خودکار کل اعضا انجام شد."))

        ttk.Button(ctrl_row, text=rtl_text("اعمال دستی"), command=apply_manual).pack(side="left", padx=3)
        ttk.Button(ctrl_row, text=rtl_text("بررسی خودکار"), command=run_auto).pack(side="left", padx=3)
        refresh_member_grid()

        # نمودار میله‌ای روی Canvas برای توزیع انواع کتاب‌ها
        canvas = tk.Canvas(win.body, bg="white", height=200, bd=1, relief="sunken")
        canvas.pack(fill="both", expand=True)
        by_type: dict[str, int] = stats["books_by_type"]  # type: ignore[assignment]
        max_val = max(by_type.values()) if by_type else 1
        colors = ["#2b6cb0", "#38a169", "#d69e2e", "#805ad5"]
        canvas.create_text(420, 18, text=rtl_text("نمودار توزیع کتاب‌ها بر اساس نوع"), font=(self.prefs.font_family, 10, "bold"))
        for idx, (btype, count) in enumerate(by_type.items()):
            x0 = 120 + idx * 150
            bar_h = int((count / max_val) * 110)
            y0 = 160 - bar_h
            canvas.create_rectangle(x0, y0, x0 + 80, 160, fill=colors[idx % len(colors)], outline="")
            canvas.create_text(x0 + 40, y0 - 10, text=str(count))
            canvas.create_text(x0 + 40, 178, text=rtl_text(BOOK_TYPE_FA.get(btype, btype)))

    def open_export_dialog(self) -> None:
        """دیالوگ ساده ذخیره گزارش اکسل (.xls) یا CSV با filedialog استاندارد Tkinter."""
        if not self._require_login():
            return
        assert self.service is not None and self.current_user is not None
        dlg = tk.Toplevel(self.root)
        dlg.title(rtl_text("خروجی گزارش اکسل / CSV"))
        apply_app_icon(dlg)
        dlg.minsize(380, 220)
        center_window(dlg, 400, 240)
        dlg.transient(self.root)
        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill="both", expand=True)

        rep_map = {
            "گزارش کتاب‌ها": "books",
            "گزارش اعضا": "members",
            "گزارش امانت‌ها": "loans",
            "گزارش امور مالی": "finance",
        }
        ttk.Label(frm, text=rtl_text("انتخاب نوع گزارش:"), anchor="e").pack(fill="x")
        rep_cb = RtlCombobox(frm, values=list(rep_map.keys()))
        rep_cb.set(rtl_text("گزارش کتاب‌ها"))
        rep_cb.pack(fill="x", pady=(2, 10))

        fmt_var = tk.StringVar(value="xls")
        RtlRadiobutton(frm, text="فایل اکسل راست‌چین (.xls)", variable=fmt_var, value="xls").pack(anchor="e", pady=2)
        RtlRadiobutton(frm, text="فایل CSV سازگار با اکسل فارسی (.csv)", variable=fmt_var, value="csv").pack(anchor="e", pady=2)

        def save_file() -> None:
            try:
                assert self.service is not None and self.current_user is not None
                rtype = rep_map[rep_cb.get_clean()]
                fmt = fmt_var.get()
                fname, _, raw = self.service.export_report(self.current_user, rtype, fmt)
                target = filedialog.asksaveasfilename(
                    parent=dlg,
                    initialfile=fname,
                    defaultextension=f".{fmt}",
                    filetypes=[("Excel XML", "*.xls"), ("CSV UTF-8", "*.csv")],
                )
                if not target:
                    return
                with open(target, "wb") as fh:
                    fh.write(raw)
                messagebox.showinfo(rtl_text("ذخیره شد"), rtl_text(f"گزارش با موفقیت ذخیره شد:\n{target}"), parent=dlg)
                dlg.destroy()
            except LibraryError as exc:
                messagebox.showerror(rtl_text("خطا"), rtl_text(exc.message), parent=dlg)

        ttk.Button(frm, text=rtl_text("ذخیره گزارش"), command=save_file).pack(fill="x", pady=10)

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    LibraryTkApp().run()


if __name__ == "__main__":
    main()
