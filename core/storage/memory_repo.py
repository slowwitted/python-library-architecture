"""مخزن داده مبتنی بر حافظه موقت (In-Memory) با کاربران هاردکدشده."""

from __future__ import annotations

import copy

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


class MemoryRepository(LibraryRepository):
    """ذخیره‌سازی در حافظه RAM؛ سریع و بدون نیاز به فایل، با کاربران هاردکدشده."""

    storage_name = "memory"
    supports_password_change = False

    def __init__(self, seed: bool = True) -> None:
        self._users: dict[str, User] = {
            u.id: u for u in build_default_users(can_change_password=False)
        }
        self._rules: LibraryRules = LibraryRules()
        self._members: dict[str, Member] = {}
        self._books: dict[str, Book] = {}
        self._loans: dict[str, Loan] = {}
        self._reservations: dict[str, Reservation] = {}
        self._manuscript_requests: dict[str, ManuscriptRequest] = {}
        self._financial_records: dict[str, FinancialRecord] = {}
        self._ebook_print_logs: dict[str, EbookPrintLog] = {}

        if seed:
            data = build_seed_data()
            self._rules = data["rules"]  # type: ignore[assignment]
            self._members = {m.id: m for m in data["members"]}  # type: ignore[union-attr]
            self._books = {b.id: b for b in data["books"]}  # type: ignore[union-attr]
            self._loans = {l.id: l for l in data["loans"]}  # type: ignore[union-attr]
            self._reservations = {r.id: r for r in data["reservations"]}  # type: ignore[union-attr]
            self._manuscript_requests = {
                mr.id: mr for mr in data["manuscript_requests"]  # type: ignore[union-attr]
            }
            self._financial_records = {
                fr.id: fr for fr in data["financial_records"]  # type: ignore[union-attr]
            }

    # --- Users ---
    def list_users(self) -> list[User]:
        return [copy.deepcopy(u) for u in self._users.values()]

    def get_user_by_username(self, username: str) -> User | None:
        for user in self._users.values():
            if user.username == username:
                return copy.deepcopy(user)
        return None

    def get_user_by_id(self, user_id: str) -> User | None:
        user = self._users.get(user_id)
        return copy.deepcopy(user) if user else None

    def save_user(self, user: User) -> User:
        if user.id in self._users and not self.supports_password_change:
            raise StorageError("در حالت حافظه موقت کاربران هاردکدشده هستند و امکان تغییر رمز وجود ندارد.")
        self._users[user.id] = copy.deepcopy(user)
        return copy.deepcopy(user)

    # --- Rules ---
    def get_rules(self) -> LibraryRules:
        return copy.deepcopy(self._rules)

    def save_rules(self, rules: LibraryRules) -> LibraryRules:
        self._rules = copy.deepcopy(rules)
        return copy.deepcopy(self._rules)

    # --- Members ---
    def list_members(self) -> list[Member]:
        return [copy.deepcopy(m) for m in self._members.values()]

    def get_member(self, member_id: str) -> Member | None:
        item = self._members.get(member_id)
        return copy.deepcopy(item) if item else None

    def save_member(self, member: Member) -> Member:
        self._members[member.id] = copy.deepcopy(member)
        return copy.deepcopy(member)

    def delete_member(self, member_id: str) -> bool:
        return self._members.pop(member_id, None) is not None

    # --- Books ---
    def list_books(self) -> list[Book]:
        return [copy.deepcopy(b) for b in self._books.values()]

    def get_book(self, book_id: str) -> Book | None:
        item = self._books.get(book_id)
        return copy.deepcopy(item) if item else None

    def save_book(self, book: Book) -> Book:
        self._books[book.id] = copy.deepcopy(book)
        return copy.deepcopy(book)

    def delete_book(self, book_id: str) -> bool:
        return self._books.pop(book_id, None) is not None

    # --- Loans ---
    def list_loans(self) -> list[Loan]:
        return [copy.deepcopy(l) for l in self._loans.values()]

    def get_loan(self, loan_id: str) -> Loan | None:
        item = self._loans.get(loan_id)
        return copy.deepcopy(item) if item else None

    def save_loan(self, loan: Loan) -> Loan:
        self._loans[loan.id] = copy.deepcopy(loan)
        return copy.deepcopy(loan)

    # --- Reservations ---
    def list_reservations(self) -> list[Reservation]:
        return [copy.deepcopy(r) for r in self._reservations.values()]

    def get_reservation(self, reservation_id: str) -> Reservation | None:
        item = self._reservations.get(reservation_id)
        return copy.deepcopy(item) if item else None

    def save_reservation(self, reservation: Reservation) -> Reservation:
        self._reservations[reservation.id] = copy.deepcopy(reservation)
        return copy.deepcopy(reservation)

    # --- Manuscript Requests ---
    def list_manuscript_requests(self) -> list[ManuscriptRequest]:
        return [copy.deepcopy(mr) for mr in self._manuscript_requests.values()]

    def get_manuscript_request(self, request_id: str) -> ManuscriptRequest | None:
        item = self._manuscript_requests.get(request_id)
        return copy.deepcopy(item) if item else None

    def save_manuscript_request(self, request: ManuscriptRequest) -> ManuscriptRequest:
        self._manuscript_requests[request.id] = copy.deepcopy(request)
        return copy.deepcopy(request)

    # --- Financial Records ---
    def list_financial_records(self) -> list[FinancialRecord]:
        return [copy.deepcopy(fr) for fr in self._financial_records.values()]

    def get_financial_record(self, record_id: str) -> FinancialRecord | None:
        item = self._financial_records.get(record_id)
        return copy.deepcopy(item) if item else None

    def save_financial_record(self, record: FinancialRecord) -> FinancialRecord:
        self._financial_records[record.id] = copy.deepcopy(record)
        return copy.deepcopy(record)

    # --- E-Book Print Logs ---
    def list_ebook_print_logs(self) -> list[EbookPrintLog]:
        return [copy.deepcopy(log) for log in self._ebook_print_logs.values()]

    def save_ebook_print_log(self, log: EbookPrintLog) -> EbookPrintLog:
        self._ebook_print_logs[log.id] = copy.deepcopy(log)
        return copy.deepcopy(log)
