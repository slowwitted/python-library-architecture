"""رابط انتزاعی (ABC) مخزن داده کتابخانه برای جداسازی کامل منطق از نحوه ذخیره‌سازی."""

from __future__ import annotations

from abc import ABC, abstractmethod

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


class LibraryRepository(ABC):
    """قرارداد واحد برای تمام موتورهای ذخیره‌سازی (Memory, JSON, SQLite)."""

    storage_name: str = "abstract"
    supports_password_change: bool = False

    # --- Users ---
    @abstractmethod
    def list_users(self) -> list[User]: ...

    @abstractmethod
    def get_user_by_username(self, username: str) -> User | None: ...

    @abstractmethod
    def get_user_by_id(self, user_id: str) -> User | None: ...

    @abstractmethod
    def save_user(self, user: User) -> User: ...

    # --- Rules ---
    @abstractmethod
    def get_rules(self) -> LibraryRules: ...

    @abstractmethod
    def save_rules(self, rules: LibraryRules) -> LibraryRules: ...

    # --- Members ---
    @abstractmethod
    def list_members(self) -> list[Member]: ...

    @abstractmethod
    def get_member(self, member_id: str) -> Member | None: ...

    @abstractmethod
    def save_member(self, member: Member) -> Member: ...

    @abstractmethod
    def delete_member(self, member_id: str) -> bool: ...

    # --- Books ---
    @abstractmethod
    def list_books(self) -> list[Book]: ...

    @abstractmethod
    def get_book(self, book_id: str) -> Book | None: ...

    @abstractmethod
    def save_book(self, book: Book) -> Book: ...

    @abstractmethod
    def delete_book(self, book_id: str) -> bool: ...

    # --- Loans ---
    @abstractmethod
    def list_loans(self) -> list[Loan]: ...

    @abstractmethod
    def get_loan(self, loan_id: str) -> Loan | None: ...

    @abstractmethod
    def save_loan(self, loan: Loan) -> Loan: ...

    # --- Reservations ---
    @abstractmethod
    def list_reservations(self) -> list[Reservation]: ...

    @abstractmethod
    def get_reservation(self, reservation_id: str) -> Reservation | None: ...

    @abstractmethod
    def save_reservation(self, reservation: Reservation) -> Reservation: ...

    # --- Manuscript Requests ---
    @abstractmethod
    def list_manuscript_requests(self) -> list[ManuscriptRequest]: ...

    @abstractmethod
    def get_manuscript_request(self, request_id: str) -> ManuscriptRequest | None: ...

    @abstractmethod
    def save_manuscript_request(self, request: ManuscriptRequest) -> ManuscriptRequest: ...

    # --- Financial Records ---
    @abstractmethod
    def list_financial_records(self) -> list[FinancialRecord]: ...

    @abstractmethod
    def get_financial_record(self, record_id: str) -> FinancialRecord | None: ...

    @abstractmethod
    def save_financial_record(self, record: FinancialRecord) -> FinancialRecord: ...

    # --- E-Book Print Logs ---
    @abstractmethod
    def list_ebook_print_logs(self) -> list[EbookPrintLog]: ...

    @abstractmethod
    def save_ebook_print_log(self, log: EbookPrintLog) -> EbookPrintLog: ...
