"""رابط کاربری ترمینال (CLI) به زبان انگلیسی با استفاده مستقیم از هسته مشترک core."""

from __future__ import annotations

from typing import Callable

from core import AuthService, LibraryService, create_repository
from core.exceptions import LibraryError
from core.models.entities import BookType, DamageLevel, FinanceType, Role, User


class TerminalLibraryApp:
    """اپلیکیشن کنسول انگلیسی برای سازگاری کامل با PowerShell و ترمینال VS Code."""

    def __init__(
        self,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self.input_fn = input_fn
        self.output_fn = output_fn
        self.repo = None
        self.auth: AuthService | None = None
        self.service: LibraryService | None = None
        self.current_user: User | None = None

    def _ask(self, prompt: str) -> str:
        return self.input_fn(prompt).strip()

    def _println(self, text: str = "") -> None:
        self.output_fn(text)

    def select_storage(self, storage_choice: str | None = None) -> None:
        """انتخاب موتور ذخیره‌سازی (memory, json, sqlite) پیش از ورود."""
        if storage_choice is None:
            self._println("\n=== Library Management System (Terminal Edition) ===")
            self._println("Select Storage Backend:")
            self._println("  1) Memory (RAM - Default, hardcoded users)")
            self._println("  2) JSON File (data/library_data.json, hardcoded users)")
            self._println("  3) SQLite Database (data/library.db, default users + password change)")
            choice = self._ask("Choice [1/2/3, default=1]: ") or "1"
            mapping = {"1": "memory", "2": "json", "3": "sqlite"}
            storage_choice = mapping.get(choice, "memory")

        self.repo = create_repository(storage_choice)
        self.auth = AuthService(self.repo)
        self.service = LibraryService(self.repo)
        self._println(f"[OK] Storage backend initialized: {self.repo.storage_name}")

    def login_loop(self) -> bool:
        """فرم ورود و اعتبارسنجی کاربر در ترمینال."""
        assert self.auth is not None
        self._println("\n--- Login (Default password for demo users: 123) ---")
        self._println("Demo users: manager | librarian | finance | member")
        for _ in range(3):
            username = self._ask("Username (or 'q' to quit): ")
            if username.lower() == "q":
                return False
            password = self._ask("Password: ")
            try:
                self.current_user = self.auth.login(username, password)
                self._println(
                    f"[OK] Welcome, {self.current_user.username} (Role: {self.current_user.role.value})"
                )
                return True
            except LibraryError as exc:
                self._println(f"[ERROR] {exc.code}: {exc.message}")
        self._println("[ERROR] Too many failed login attempts.")
        return False

    def run(self, storage_choice: str | None = None) -> None:
        """حلقه اصلی اجرای برنامه ترمینال."""
        self.select_storage(storage_choice)
        if not self.login_loop():
            return
        assert self.current_user is not None
        while True:
            self._print_menu()
            cmd = self._ask("Select option: ")
            if cmd == "0":
                self._println("Goodbye!")
                break
            try:
                self._dispatch(cmd)
            except LibraryError as exc:
                self._println(f"[ERROR] {exc.code}: {exc.message}")
            except ValueError as exc:
                self._println(f"[INPUT ERROR] {exc}")

    def _print_menu(self) -> None:
        assert self.current_user is not None
        role = self.current_user.role
        self._println(f"\n================ MAIN MENU ({role.value.upper()}) ================")
        self._println("  1) List All Books & Inventory")
        self._println("  2) Search (Single / Combined: Books, Available, Members, Loans, Finance)")
        self._println("  3) Borrow Book (Standard / Multi-Volume)")
        self._println("  4) Reserve Book")
        self._println("  5) Manuscript Queue & Appointments")
        if role in (Role.LIBRARIAN, Role.MANAGER):
            self._println("  6) Return Book (Late Fine & Damage Calculation)")
            self._println("  7) Add New Book")
            self._println("  8) Register New Member")
        if role in (Role.FINANCE, Role.MANAGER):
            self._println("  9) Finance Management (Pay / Renew Membership)")
        if role == Role.MANAGER:
            self._println(" 10) Library Rules Management")
            self._println(" 11) Manager Statistics Summary")
        if self.repo and self.repo.supports_password_change:
            self._println(" 12) Change Password (SQLite)")
        if role in (Role.LIBRARIAN, Role.FINANCE, Role.MANAGER):
            self._println(" 13) Export Report (Excel .xls / CSV)")
        self._println("  0) Exit")

    def _dispatch(self, cmd: str) -> None:
        assert self.service is not None and self.current_user is not None and self.auth is not None
        user = self.current_user

        if cmd == "1":
            for b in self.service.list_books():
                vol_info = (
                    f" | Volumes: { {k: v['available'] for k, v in b.volumes.items()} }"
                    if b.book_type == BookType.MULTI_VOLUME
                    else ""
                )
                self._println(
                    f"  [{b.id}] {b.isbn} | type={b.book_type.value} | "
                    f"avail={b.available_copies}/{b.total_copies} | price={b.price:,.0f}{vol_info}"
                )
        elif cmd == "2":
            self._handle_search()
        elif cmd == "3":
            book_id = self._ask("Book ID: ")
            member_id = None if user.role == Role.MEMBER else self._ask("Member ID: ")
            vol_str = self._ask("Volume number (leave blank if single-volume): ")
            vol_num = int(vol_str) if vol_str else None
            loan = self.service.borrow_book(user, book_id=book_id, member_id=member_id, volume_number=vol_num)
            self._println(f"[OK] Borrowed! Loan ID={loan.id}, Due={loan.due_date}")
        elif cmd == "4":
            book_id = self._ask("Book ID to reserve: ")
            member_id = None if user.role == Role.MEMBER else self._ask("Member ID: ")
            res, fin = self.service.reserve_book(user, book_id=book_id, member_id=member_id)
            self._println(f"[OK] Reserved! ID={res.id}, Fee={fin.amount:,.0f}")
        elif cmd == "5":
            self._handle_manuscripts()
        elif cmd == "6":
            loan_id = self._ask("Loan ID to return: ")
            dmg = self._ask("Damage level [none/minor/moderate/severe/lost, default=none]: ") or "none"
            result = self.service.return_book(user, loan_id=loan_id, damage_level=DamageLevel(dmg))
            self._println(
                f"[OK] Returned! Overdue days={result['overdue_days']}, "
                f"Late fine={result['late_fine']:,.0f}, Damage fee={result['damage_fee']:,.0f}"
            )
        elif cmd == "7":
            isbn = self._ask("ISBN: ")
            title = self._ask("Title: ")
            author = self._ask("Author: ")
            publisher = self._ask("Publisher: ")
            year = int(self._ask("Year (e.g. 2024): ") or "2024")
            category = self._ask("Category: ") or "General"
            btype = BookType(self._ask("Type [standard/multi_volume/manuscript/ebook]: ") or "standard")
            price = float(self._ask("Price: ") or "300000")
            volumes = None
            copies = 1
            if btype == BookType.MULTI_VOLUME:
                raw = self._ask("Volumes as 'vol:copies,vol:copies' (e.g. 1:3,2:2): ")
                volumes = {int(p.split(":")[0]): int(p.split(":")[1]) for p in raw.split(",") if ":" in p}
            else:
                copies = int(self._ask("Total copies: ") or "1")
            book = self.service.add_book(
                user, isbn, title, author, publisher, year, category, btype, price, copies, volumes
            )
            self._println(f"[OK] Book added: ID={book.id}")
        elif cmd == "8":
            name = self._ask("Full name: ")
            nid = self._ask("National ID: ")
            phone = self._ask("Phone: ")
            paid = self._ask("Registration fee paid now? [y/n]: ").lower() == "y"
            mem, fin = self.service.register_member(user, name, nid, phone, paid_immediately=paid)
            self._println(f"[OK] Member registered: ID={mem.id}, Code={mem.member_code}, Fee={fin.amount:,.0f}")
        elif cmd == "9":
            self._println("  a) Mark Financial Record Paid  |  b) Renew Annual Membership")
            sub = self._ask("Action [a/b]: ").lower()
            if sub == "a":
                fid = self._ask("Financial Record ID: ")
                rec = self.service.mark_financial_record_paid(user, fid)
                self._println(f"[OK] Record {rec.id} marked as PAID.")
            elif sub == "b":
                mid = self._ask("Member ID: ")
                mem, fin = self.service.renew_membership(user, mid)
                self._println(f"[OK] Renewed until {mem.membership_expires_at}, Fee={fin.amount:,.0f}")
        elif cmd == "10":
            rules = self.service.get_rules()
            self._println(f"Current Rules: {rules.to_dict()}")
            field = self._ask("Rule field to update (blank to cancel): ")
            if field:
                val = self._ask(f"New value for {field}: ")
                updated = self.service.update_rules(user, **{field: val})
                self._println(f"[OK] Updated rules: {updated.to_dict()}")
        elif cmd == "11":
            stats = self.service.get_dashboard_stats(user)
            self._println("--- Manager Statistics ---")
            for k, v in stats.items():
                self._println(f"  {k}: {v}")
        elif cmd == "12":
            old_p = self._ask("Current password: ")
            new_p = self._ask("New password (min 4 chars): ")
            self.auth.change_password(user, old_p, new_p)
            self._println("[OK] Password updated successfully.")
        elif cmd == "13":
            rtype = self._ask("Report [books/members/loans/finance, default=books]: ") or "books"
            fmt = self._ask("Format [xls/csv, default=xls]: ") or "xls"
            fname, _, raw = self.service.export_report(user, rtype, fmt)
            out_path = f"data/{fname}"
            import os
            os.makedirs("data", exist_ok=True)
            with open(out_path, "wb") as fh:
                fh.write(raw)
            self._println(f"[OK] Report saved to {out_path} ({len(raw)} bytes)")
        else:
            self._println("[WARN] Unknown option.")

    def _handle_search(self) -> None:
        assert self.service is not None and self.current_user is not None
        self._println("Search Domain: 1) All Books  2) Available Books  3) Members  4) Loans  5) Finance")
        domain = self._ask("Domain [1-5]: ")
        query = self._ask("General keyword (optional): ") or None
        if domain in ("1", "2"):
            author = self._ask("Filter Author (optional): ") or None
            btype = self._ask("Filter BookType [standard/multi_volume/manuscript/ebook] (optional): ") or None
            results = (
                self.service.search_available_books(query=query, author=author, book_type=btype)
                if domain == "2"
                else self.service.search_books(query=query, author=author, book_type=btype)
            )
            self._println(f"Found {len(results)} book(s):")
            for b in results:
                self._println(f"  [{b.id}] {b.isbn} | {b.book_type.value} | avail={b.available_copies}/{b.total_copies}")
        elif domain == "3":
            code = self._ask("Filter Member Code (optional): ") or None
            results = self.service.search_members(self.current_user, query=query, member_code=code)
            self._println(f"Found {len(results)} member(s):")
            for m in results:
                self._println(f"  [{m.id}] {m.member_code} | phone={m.phone} | active={m.is_active}")
        elif domain == "4":
            status = self._ask("Filter Status [active/returned/overdue] (optional): ") or None
            results = self.service.search_loans(self.current_user, query=query, status=status)
            self._println(f"Found {len(results)} loan(s):")
            for l in results:
                self._println(f"  [{l.id}] member={l.member_id} book={l.book_id} vol={l.volume_number} status={l.status.value}")
        elif domain == "5":
            rtype = self._ask("Filter Type (optional): ") or None
            paid_s = self._ask("Filter Paid [y/n/blank]: ").lower()
            is_paid = True if paid_s == "y" else (False if paid_s == "n" else None)
            results = self.service.search_financial_records(
                self.current_user, query=query, record_type=rtype, is_paid=is_paid
            )
            self._println(f"Found {len(results)} financial record(s):")
            for fr in results:
                self._println(f"  [{fr.id}] member={fr.member_id} type={fr.record_type.value} amount={fr.amount:,.0f} paid={fr.is_paid}")

    def _handle_manuscripts(self) -> None:
        assert self.service is not None and self.current_user is not None
        user = self.current_user
        self._println("Manuscript Actions: 1) List Requests  2) Join Waiting Queue  3) Approve & Schedule  4) Complete Visit")
        act = self._ask("Action [1-4]: ")
        if act == "1":
            for mr in self.service.list_manuscript_requests(user):
                self._println(
                    f"  [{mr.id}] book={mr.book_id} member={mr.member_id} pos={mr.queue_position} "
                    f"status={mr.status.value} perm={mr.permission_code} date={mr.appointment_date}"
                )
        elif act == "2":
            bid = self._ask("Manuscript Book ID: ")
            mid = None if user.role == Role.MEMBER else self._ask("Member ID: ")
            notes = self._ask("Notes: ")
            req = self.service.request_manuscript(user, book_id=bid, member_id=mid, notes=notes)
            self._println(f"[OK] Added to waiting queue! Request ID={req.id}, Position={req.queue_position}")
        elif act == "3":
            rid = self._ask("Request ID: ")
            dt = self._ask("Appointment Date (e.g. 2026-12-20): ")
            slot = self._ask("Time Slot (e.g. 10:00-12:00): ")
            req = self.service.approve_and_schedule_manuscript(user, rid, dt, slot)
            self._println(f"[OK] Scheduled! Permission={req.permission_code}")
        elif act == "4":
            rid = self._ask("Request ID: ")
            dmg = self._ask("Damage [none/minor/moderate/severe/lost]: ") or "none"
            req, fin = self.service.complete_manuscript_visit(user, rid, DamageLevel(dmg))
            self._println(f"[OK] Completed! Extra manuscript damage fee={fin.amount if fin else 0:,.0f}")


def main() -> None:
    TerminalLibraryApp().run()


if __name__ == "__main__":
    main()
