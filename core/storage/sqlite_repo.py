"""مخزن داده مبتنی بر SQLite با پشتیبانی از کاربران پیش‌فرض و تغییر رمز عبور."""

from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from typing import Iterator

from core.exceptions import StorageError
from core.models.entities import (
    Book,
    EbookPrintLog,
    FinancialRecord,
    LibraryRules,
    Loan,
    ManuscriptRequest,
    Member,
    Reservation,
    User,
)
from core.storage.base import LibraryRepository
from core.storage.seed import build_default_users, build_seed_data


class SqliteRepository(LibraryRepository):
    """ذخیره‌سازی رابطه‌ای در SQLite با تراکنش امن و قابلیت تغییر رمز عبور کاربران."""

    storage_name = "sqlite"
    supports_password_change = True

    def __init__(self, db_path: str | Path = "data/library.db", seed: bool = True) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._ensure_default_users()
        if seed:
            self._seed_if_empty()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """کانتکست‌منیجر مدیریت اتصال و تراکنش SQLite."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise StorageError(f"خطای پایگاه داده SQLite: {exc}") from exc
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rules (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS members (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS books (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS loans (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reservations (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS manuscript_requests (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS financial_records (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ebook_print_logs (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                """
            )

    def _ensure_default_users(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count == 0:
                for user in build_default_users(can_change_password=True):
                    conn.execute(
                        "INSERT INTO users (id, username, payload) VALUES (?, ?, ?)",
                        (user.id, user.username, json.dumps(user.to_dict(), ensure_ascii=False)),
                    )

    def _seed_if_empty(self) -> None:
        with self._connect() as conn:
            has_rules = conn.execute("SELECT COUNT(*) FROM rules").fetchone()[0]
            has_books = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
            if has_rules == 0:
                seed_data = build_seed_data()
                conn.execute(
                    "INSERT INTO rules (id, payload) VALUES (1, ?)",
                    (json.dumps(seed_data["rules"].to_dict(), ensure_ascii=False),),  # type: ignore[union-attr]
                )
            if has_books == 0:
                seed_data = build_seed_data()
                for m in seed_data["members"]:  # type: ignore[union-attr]
                    conn.execute(
                        "INSERT OR IGNORE INTO members (id, payload) VALUES (?, ?)",
                        (m.id, json.dumps(m.to_dict(), ensure_ascii=False)),
                    )
                for b in seed_data["books"]:  # type: ignore[union-attr]
                    conn.execute(
                        "INSERT OR IGNORE INTO books (id, payload) VALUES (?, ?)",
                        (b.id, json.dumps(b.to_dict(), ensure_ascii=False)),
                    )
                for l in seed_data["loans"]:  # type: ignore[union-attr]
                    conn.execute(
                        "INSERT OR IGNORE INTO loans (id, payload) VALUES (?, ?)",
                        (l.id, json.dumps(l.to_dict(), ensure_ascii=False)),
                    )
                for mr in seed_data["manuscript_requests"]:  # type: ignore[union-attr]
                    conn.execute(
                        "INSERT OR IGNORE INTO manuscript_requests (id, payload) VALUES (?, ?)",
                        (mr.id, json.dumps(mr.to_dict(), ensure_ascii=False)),
                    )
                for fr in seed_data["financial_records"]:  # type: ignore[union-attr]
                    conn.execute(
                        "INSERT OR IGNORE INTO financial_records (id, payload) VALUES (?, ?)",
                        (fr.id, json.dumps(fr.to_dict(), ensure_ascii=False)),
                    )

    # --- Users ---
    def list_users(self) -> list[User]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload FROM users").fetchall()
            return [User.from_dict(json.loads(r["payload"])) for r in rows]

    def get_user_by_username(self, username: str) -> User | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM users WHERE username = ?", (username,)
            ).fetchone()
            return User.from_dict(json.loads(row["payload"])) if row else None

    def get_user_by_id(self, user_id: str) -> User | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM users WHERE id = ?", (user_id,)).fetchone()
            return User.from_dict(json.loads(row["payload"])) if row else None

    def save_user(self, user: User) -> User:
        user.can_change_password = True
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO users (id, username, payload) VALUES (?, ?, ?)",
                (user.id, user.username, json.dumps(user.to_dict(), ensure_ascii=False)),
            )
        return user

    # --- Rules ---
    def get_rules(self) -> LibraryRules:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM rules WHERE id = 1").fetchone()
            if not row:
                return LibraryRules()
            return LibraryRules.from_dict(json.loads(row["payload"]))

    def save_rules(self, rules: LibraryRules) -> LibraryRules:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO rules (id, payload) VALUES (1, ?)",
                (json.dumps(rules.to_dict(), ensure_ascii=False),),
            )
        return rules

    # لیست سفید نام جدول‌ها جهت جلوگیری قطعی از هرگونه SQL Injection در نام جدول
    ALLOWED_TABLES: frozenset[str] = frozenset(
        {
            "members",
            "books",
            "loans",
            "reservations",
            "manuscript_requests",
            "financial_records",
            "ebook_print_logs",
        }
    )

    def _check_table(self, table: str) -> str:
        if table not in self.ALLOWED_TABLES:
            raise StorageError(f"نام جدول غیرمجاز است: {table}")
        return table

    # --- Generic table helpers (تمامی مقادیر با پارامتر امن ? ارسال می‌شوند) ---
    def _list_table(self, table: str) -> list[dict]:
        safe_table = self._check_table(table)
        with self._connect() as conn:
            rows = conn.execute(f"SELECT payload FROM {safe_table}").fetchall()
            return [json.loads(r["payload"]) for r in rows]

    def _get_table(self, table: str, item_id: str) -> dict | None:
        safe_table = self._check_table(table)
        with self._connect() as conn:
            row = conn.execute(f"SELECT payload FROM {safe_table} WHERE id = ?", (item_id,)).fetchone()
            return json.loads(row["payload"]) if row else None

    def _save_table(self, table: str, item_id: str, data: dict) -> None:
        safe_table = self._check_table(table)
        with self._connect() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO {safe_table} (id, payload) VALUES (?, ?)",
                (item_id, json.dumps(data, ensure_ascii=False)),
            )

    def _delete_table(self, table: str, item_id: str) -> bool:
        safe_table = self._check_table(table)
        with self._connect() as conn:
            cur = conn.execute(f"DELETE FROM {safe_table} WHERE id = ?", (item_id,))
            return cur.rowcount > 0

    # --- Members ---
    def list_members(self) -> list[Member]:
        return [Member.from_dict(d) for d in self._list_table("members")]

    def get_member(self, member_id: str) -> Member | None:
        d = self._get_table("members", member_id)
        return Member.from_dict(d) if d else None

    def save_member(self, member: Member) -> Member:
        self._save_table("members", member.id, member.to_dict())
        return member

    def delete_member(self, member_id: str) -> bool:
        return self._delete_table("members", member_id)

    # --- Books ---
    def list_books(self) -> list[Book]:
        return [Book.from_dict(d) for d in self._list_table("books")]

    def get_book(self, book_id: str) -> Book | None:
        d = self._get_table("books", book_id)
        return Book.from_dict(d) if d else None

    def save_book(self, book: Book) -> Book:
        self._save_table("books", book.id, book.to_dict())
        return book

    def delete_book(self, book_id: str) -> bool:
        return self._delete_table("books", book_id)

    # --- Loans ---
    def list_loans(self) -> list[Loan]:
        return [Loan.from_dict(d) for d in self._list_table("loans")]

    def get_loan(self, loan_id: str) -> Loan | None:
        d = self._get_table("loans", loan_id)
        return Loan.from_dict(d) if d else None

    def save_loan(self, loan: Loan) -> Loan:
        self._save_table("loans", loan.id, loan.to_dict())
        return loan

    # --- Reservations ---
    def list_reservations(self) -> list[Reservation]:
        return [Reservation.from_dict(d) for d in self._list_table("reservations")]

    def get_reservation(self, reservation_id: str) -> Reservation | None:
        d = self._get_table("reservations", reservation_id)
        return Reservation.from_dict(d) if d else None

    def save_reservation(self, reservation: Reservation) -> Reservation:
        self._save_table("reservations", reservation.id, reservation.to_dict())
        return reservation

    # --- Manuscript Requests ---
    def list_manuscript_requests(self) -> list[ManuscriptRequest]:
        return [ManuscriptRequest.from_dict(d) for d in self._list_table("manuscript_requests")]

    def get_manuscript_request(self, request_id: str) -> ManuscriptRequest | None:
        d = self._get_table("manuscript_requests", request_id)
        return ManuscriptRequest.from_dict(d) if d else None

    def save_manuscript_request(self, request: ManuscriptRequest) -> ManuscriptRequest:
        self._save_table("manuscript_requests", request.id, request.to_dict())
        return request

    # --- Financial Records ---
    def list_financial_records(self) -> list[FinancialRecord]:
        return [FinancialRecord.from_dict(d) for d in self._list_table("financial_records")]

    def get_financial_record(self, record_id: str) -> FinancialRecord | None:
        d = self._get_table("financial_records", record_id)
        return FinancialRecord.from_dict(d) if d else None

    def save_financial_record(self, record: FinancialRecord) -> FinancialRecord:
        self._save_table("financial_records", record.id, record.to_dict())
        return record

    # --- E-Book Print Logs ---
    def list_ebook_print_logs(self) -> list[EbookPrintLog]:
        return [EbookPrintLog.from_dict(d) for d in self._list_table("ebook_print_logs")]

    def save_ebook_print_log(self, log: EbookPrintLog) -> EbookPrintLog:
        self._save_table("ebook_print_logs", log.id, log.to_dict())
        return log
