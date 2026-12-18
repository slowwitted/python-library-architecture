"""ویجت‌های کاملاً راست‌چین (RTL)، موتور MDI و مدیریت فونت/سایز در Tkinter."""

from __future__ import annotations

import ctypes
import json
from pathlib import Path
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Any, Callable


RLM = "\u200f"  # کاراکتر Right-to-Left Mark برای نمایش صحیح متن فارسی و اعداد

POPULAR_FONTS = [
    "IRANSans",
    "Tahoma",
    "Segoe UI",
    "Vazirmatn",
    "B Nazanin",
    "B Mitra",
    "Arial",
    "Calibri",
    "Times New Roman",
]


def rtl_text(text: str) -> str:
    """افزودن علامت راست‌چین برای نمایش صحیح عبارات ترکیبی فارسی/انگلیسی."""
    if not text:
        return ""
    return text if text.startswith(RLM) else f"{RLM}{text}"


def center_window(win: tk.Tk | tk.Toplevel, width: int, height: int) -> tuple[int, int]:
    """قرار دادن پنجره (اصلی یا دیالوگ) دقیقاً در مرکز صفحه نمایش."""
    win.update_idletasks()
    screen_w = win.winfo_screenwidth()
    screen_h = win.winfo_screenheight()
    x = max(0, (screen_w - width) // 2)
    y = max(0, (screen_h - height) // 2)
    win.geometry(f"{width}x{height}+{x}+{y}")
    return x, y


def register_windows_app_id() -> None:
    """ثبت شناسه اختصاصی برنامه در ویندوز (باید پیش از ساخت tk.Tk صدا زده شود)."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "LibraryManagement.DesktopApp.1"
            )
        except Exception:
            pass


def apply_app_icon(win: tk.Tk | tk.Toplevel) -> bool:
    """اعمال آیکون چندسایزه اختصاصی کتابخانه برای نوار عنوان، دیالوگ‌ها و تسکبار ویندوز."""
    assets_dir = Path(__file__).resolve().parent / "assets"
    ico_path = (assets_dir / "library.ico").resolve()
    applied = False

    if ico_path.exists():
        try:
            if isinstance(win, tk.Tk):
                win.iconbitmap(default=str(ico_path))
            else:
                win.iconbitmap(str(ico_path))
            applied = True
        except tk.TclError:
            pass

        # اعمال مستقیم آیکون کوچک (نوار عنوان) و بزرگ (تسکبار و Alt+Tab) از طریق Win32 API
        if sys.platform == "win32":
            try:
                win.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
                IMAGE_ICON = 1
                LR_LOADFROMFILE = 0x0010
                WM_SETICON = 0x0080
                hicon_small = ctypes.windll.user32.LoadImageW(
                    None, str(ico_path), IMAGE_ICON, 16, 16, LR_LOADFROMFILE
                )
                hicon_big = ctypes.windll.user32.LoadImageW(
                    None, str(ico_path), IMAGE_ICON, 48, 48, LR_LOADFROMFILE
                )
                if hicon_small:
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 0, hicon_small)
                if hicon_big:
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 1, hicon_big)
                win._app_icon_handles = (hicon_small, hicon_big)  # type: ignore[attr-defined]
                applied = True
            except Exception:
                pass

    return applied


class UiPreferences:
    """مدیریت و ذخیره فونت و اندازه نمایش پیش‌فرض برای نسخه Tkinter."""

    def __init__(self, prefs_path: str | Path = "tkinter_app/ui_prefs.json") -> None:
        self.prefs_path = Path(prefs_path)
        self.font_family: str = "IRANSans"
        self.font_size: int = 10
        self.load()

    def load(self) -> None:
        if self.prefs_path.exists():
            try:
                data = json.loads(self.prefs_path.read_text(encoding="utf-8"))
                self.font_family = str(data.get("font_family", "IRANSans"))
                self.font_size = int(data.get("font_size", 10))
            except (OSError, ValueError, json.JSONDecodeError):
                pass

    def save(self) -> None:
        self.prefs_path.parent.mkdir(parents=True, exist_ok=True)
        self.prefs_path.write_text(
            json.dumps(
                {"font_family": self.font_family, "font_size": self.font_size},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    def apply_to_root(self, root: tk.Tk) -> None:
        """اعمال زنده فونت و سایز به تمام ویجت‌ها، منوها و Treeview."""
        for fname in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
            try:
                f = tkfont.nametofont(fname)
                f.configure(family=self.font_family, size=self.font_size)
            except tk.TclError:
                pass
        style = ttk.Style(root)
        style.configure(".", font=(self.font_family, self.font_size))
        style.configure(
            "Treeview",
            font=(self.font_family, self.font_size),
            rowheight=max(24, int(self.font_size * 2.5)),
        )
        style.configure(
            "Treeview.Heading",
            font=(self.font_family, self.font_size, "bold"),
        )


class RtlMenuBar(tk.Frame):
    """نوار منوی کاملاً راست‌چین با ترتیب راست‌به‌چپ و بازشدن زیرمنوهای tk.Menu از راست به چپ.

    در هر بار کلیک، مختصات لحظه‌ای دکمه منو روی صفحه (winfo_rootx/y) محاسبه می‌شود
    تا حتی پس از جابه‌جایی پنجره اصلی نیز منوها دقیقاً از لبه راست به سمت چپ باز شوند.
    """

    def __init__(self, master: tk.Widget) -> None:
        super().__init__(master, bg="#f0f0f0", bd=0, highlightthickness=0)
        self.pack(side="top", fill="x")
        self._divider = tk.Frame(master, height=1, bg="#cbd5e1")
        self._divider.pack(side="top", fill="x")
        self.items: list[tuple[str, tk.Label, tk.Menu]] = []
        self._active_menu: tk.Menu | None = None

    def add_cascade(self, label: str, menu: tk.Menu) -> tk.Label:
        """افزودن منوی جدید از سمت راست به چپ."""
        btn = tk.Label(
            self,
            text=rtl_text(label),
            bg="#f0f0f0",
            fg="#0f172a",
            font="TkMenuFont",
            padx=12,
            pady=5,
            anchor="e",
            justify="right",
            cursor="hand2",
        )
        btn.pack(side="right", padx=(0, 2))

        btn.bind("<Enter>", lambda _e, b=btn: b.configure(bg="#cce4f7"))
        btn.bind("<Leave>", lambda _e, b=btn: b.configure(bg="#f0f0f0"))
        btn.bind("<Button-1>", lambda _e, b=btn, m=menu: self.open_menu(b, m))
        self.items.append((label, btn, menu))
        return btn

    def compute_popup_position(self, btn: tk.Widget, menu: tk.Menu) -> tuple[int, int]:
        """محاسبه مختصات باز شدن منو از راست به چپ (تراز با لبه راست دکمه منو)."""
        btn.update_idletasks()
        menu.update_idletasks()
        right_edge = btn.winfo_rootx() + btn.winfo_width()
        menu_width = max(menu.winfo_reqwidth(), btn.winfo_width())
        popup_x = max(0, right_edge - menu_width)
        popup_y = btn.winfo_rooty() + btn.winfo_height()
        return popup_x, popup_y

    def open_menu(self, btn: tk.Widget, menu: tk.Menu) -> None:
        """باز کردن پنجره tk.Menu از راست به چپ دقیقاً در موقعیت فعلی دکمه."""
        if self._active_menu is not None:
            try:
                self._active_menu.unpost()
            except tk.TclError:
                pass
        popup_x, popup_y = self.compute_popup_position(btn, menu)
        self._active_menu = menu
        try:
            menu.tk_popup(popup_x, popup_y)
        finally:
            menu.grab_release()


class RtlCheckbutton(ttk.Frame):
    """چک‌باکس راست‌چین: متن به‌جای متن داخلی چک‌باکس، با Label راست‌چین نوشته می‌شود."""

    def __init__(
        self,
        master: tk.Widget,
        text: str,
        variable: tk.BooleanVar,
        command: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master)
        self.variable = variable
        self.command = command
        # نشانگر چک‌باکس در سمت راست و برچسب متن راست‌چین در سمت چپ آن
        self.box = ttk.Checkbutton(self, text="", variable=variable, command=command)
        self.box.pack(side="right", padx=(4, 0))
        self.label = ttk.Label(self, text=rtl_text(text), anchor="e", justify="right", cursor="hand2")
        self.label.pack(side="right", padx=(0, 4))
        self.label.bind("<Button-1>", self._toggle)

    def _toggle(self, _event: tk.Event) -> None:
        self.variable.set(not self.variable.get())
        if self.command:
            self.command()


class RtlRadiobutton(ttk.Frame):
    """رادیوباتن راست‌چین: متن با Label راست‌چین مجزا کنار دایره رادیوباتن در سمت راست."""

    def __init__(
        self,
        master: tk.Widget,
        text: str,
        variable: tk.Variable,
        value: Any,
        command: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(master)
        self.variable = variable
        self.value = value
        self.command = command
        self.radio = ttk.Radiobutton(self, text="", variable=variable, value=value, command=command)
        self.radio.pack(side="right", padx=(4, 0))
        self.label = ttk.Label(self, text=rtl_text(text), anchor="e", justify="right", cursor="hand2")
        self.label.pack(side="right", padx=(0, 4))
        self.label.bind("<Button-1>", self._select)

    def _select(self, _event: tk.Event) -> None:
        self.variable.set(self.value)
        if self.command:
            self.command()


class RtlCombobox(ttk.Combobox):
    """دراپ‌داون (Combobox) با راست‌چین شدن متن و لیست بازشونده."""

    def __init__(self, master: tk.Widget, values: list[str] | None = None, **kwargs: Any) -> None:
        rtl_vals = [rtl_text(v) for v in (values or [])]
        kwargs.setdefault("justify", "right")
        kwargs.setdefault("state", "readonly")
        super().__init__(master, values=rtl_vals, **kwargs)
        self.bind("<Button-1>", self._align_popdown, add="+")

    def _align_popdown(self, _event: tk.Event) -> None:
        try:
            popdown = self.tk.eval(f"ttk::combobox::PopdownWindow {self}")
            self.tk.call(f"{popdown}.f.l", "configure", "-justify", "right")
        except tk.TclError:
            pass

    def get_clean(self) -> str:
        """دریافت مقدار بدون کاراکتر RLM."""
        return self.get().lstrip(RLM).strip()


class RtlDataGrid(ttk.Frame):
    """DataGridView راست‌چین مبتنی بر ttk.Treeview با اسکرول‌بار افقی و عمودی."""

    def __init__(
        self,
        master: tk.Widget,
        columns: list[tuple[str, str, int]],
    ) -> None:
        """columns: لیستی از (کلید ستون، عنوان فارسی، عرض پیش‌فرض) از راست به چپ."""
        super().__init__(master)
        # معکوس کردن ترتیب ستون‌ها تا اولین ستون در سمت راست نمایش داده شود (الگوی RTL)
        self._rtl_columns = list(reversed(columns))
        col_ids = [c[0] for c in self._rtl_columns]

        self.tree = ttk.Treeview(self, columns=col_ids, show="headings", selectmode="browse")
        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        for cid, title, width in self._rtl_columns:
            self.tree.heading(cid, text=rtl_text(title), anchor="e")
            self.tree.column(cid, width=width, anchor="e", stretch=True)

        y_scroll.pack(side="left", fill="y")
        x_scroll.pack(side="bottom", fill="x")
        self.tree.pack(side="right", fill="both", expand=True)

    def clear(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)

    def load_rows(self, rows: list[dict[str, Any]]) -> None:
        """بارگذاری ردیف‌ها با حفظ ترتیب راست‌به‌چپ ستون‌ها."""
        self.clear()
        for row in rows:
            values = [rtl_text(str(row.get(cid, ""))) for cid, _, _ in self._rtl_columns]
            iid = str(row.get("_iid", "")) or None
            if iid:
                self.tree.insert("", "end", iid=iid, values=values)
            else:
                self.tree.insert("", "end", values=values)

    def get_selected_iid(self) -> str | None:
        sel = self.tree.selection()
        return sel[0] if sel else None


class MdiChildWindow(tk.Frame):
    """پنجره فرزند داخلی در محیط MDI با نوار عنوان، قابلیت جابه‌جایی، بزرگ‌نمایی و بستن."""

    def __init__(
        self,
        desktop: MdiDesktop,
        title: str,
        width: int = 760,
        height: int = 470,
        x: int = 20,
        y: int = 20,
    ) -> None:
        super().__init__(desktop, bd=2, relief="raised", bg="#f4f6f9")
        self.desktop = desktop
        self._drag_x = 0
        self._drag_y = 0
        self._maximized = False
        self._restore_geom = (x, y, width, height)

        # نوار عنوان راست‌چین پنجره MDI
        self.title_bar = tk.Frame(self, bg="#1e3a5f", height=30)
        self.title_bar.pack(side="top", fill="x")

        btn_close = tk.Button(
            self.title_bar,
            text="✕",
            bg="#c0392b",
            fg="white",
            bd=0,
            padx=8,
            command=self.close,
            cursor="hand2",
        )
        btn_close.pack(side="left", padx=2, pady=2)

        btn_max = tk.Button(
            self.title_bar,
            text="□",
            bg="#2c5282",
            fg="white",
            bd=0,
            padx=8,
            command=self.toggle_maximize,
            cursor="hand2",
        )
        btn_max.pack(side="left", padx=2, pady=2)

        self.title_label = tk.Label(
            self.title_bar,
            text=rtl_text(title),
            bg="#1e3a5f",
            fg="white",
            anchor="e",
            justify="right",
        )
        self.title_label.pack(side="right", fill="x", expand=True, padx=8)

        # بدنه محتوا
        self.body = ttk.Frame(self, padding=8)
        self.body.pack(side="top", fill="both", expand=True)

        # رویدادهای درگ و فوکوس
        for w in (self.title_bar, self.title_label):
            w.bind("<Button-1>", self._start_drag)
            w.bind("<B1-Motion>", self._on_drag)
        self.bind("<Button-1>", lambda _e: self.lift())

        self.place(x=x, y=y, width=width, height=height)

    def _start_drag(self, event: tk.Event) -> None:
        self.lift()
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_drag(self, event: tk.Event) -> None:
        if self._maximized:
            return
        nx = max(0, self.winfo_x() + event.x - self._drag_x)
        ny = max(0, self.winfo_y() + event.y - self._drag_y)
        self.place(x=nx, y=ny)

    def toggle_maximize(self) -> None:
        if not self._maximized:
            self._restore_geom = (
                self.winfo_x(),
                self.winfo_y(),
                self.winfo_width(),
                self.winfo_height(),
            )
            dw = max(400, self.desktop.winfo_width() - 8)
            dh = max(300, self.desktop.winfo_height() - 8)
            self.place(x=4, y=4, width=dw, height=dh)
            self._maximized = True
        else:
            x, y, w, h = self._restore_geom
            self.place(x=x, y=y, width=w, height=h)
            self._maximized = False
        self.lift()

    def close(self) -> None:
        self.desktop.remove_child(self)
        self.destroy()


class MdiDesktop(tk.Frame):
    """بوم کاری MDI برای میزبانی و چیدمان هم‌زمان چند پنجره داخلی."""

    def __init__(self, master: tk.Widget) -> None:
        super().__init__(master, bg="#dbe4ee")
        self.children_windows: list[MdiChildWindow] = []
        self._offset = 0

    def open_window(
        self,
        title: str,
        width: int = 780,
        height: int = 480,
    ) -> MdiChildWindow:
        x = 20 + (self._offset * 28) % 180
        y = 16 + (self._offset * 24) % 140
        self._offset += 1
        win = MdiChildWindow(self, title=title, width=width, height=height, x=x, y=y)
        self.children_windows.append(win)
        win.lift()
        return win

    def remove_child(self, win: MdiChildWindow) -> None:
        if win in self.children_windows:
            self.children_windows.remove(win)

    def cascade_windows(self) -> None:
        """چیدمان آبشاری پنجره‌های باز MDI."""
        for idx, win in enumerate(self.children_windows):
            win._maximized = False
            win.place(x=16 + idx * 28, y=16 + idx * 28, width=760, height=460)
            win.lift()

    def close_all(self) -> None:
        for win in list(self.children_windows):
            win.close()
