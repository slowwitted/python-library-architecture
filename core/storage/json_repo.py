"""مخزن داده مبتنی بر فایل JSON با نوشتن اتمیک و کاربران هاردکدشده."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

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


class JsonRepository(LibraryRepository):
    """ذخیره‌سازی ماندگار در فایل JSON؛ کاربران سیستم به‌صورت هاردکدشده هستند."""

    storage_name = "json"
    supports_password_change = False

    def __init__(self, file_path: str | Path = "data/library_data.json", seed: bool = True) -> None:
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        # کاربران در حالت JSON هاردکدشده هستند
        self._hardcoded_users: list[User] = build_default_users(can_change_password=False)
        if not self.file_path.exists():
            if seed:
                seed_data = build_seed_data()
                payload = {
                    "rules": seed_data["rules"].to_dict(),  # type: ignore[union-attr]
                    "members": [m.to_dict() for m in seed_data["members"]],  # type: ignore[union-attr]
                    "books": [b.to_dict() for b in seed_data["books"]],  # type: ignore[union-attr]
                    "loans": [l.to_dict() for l in seed_data["loans"]],  # type: ignore[union-attr]
                    "reservations": [r.to_dict() for r in seed_data["reservations"]],  # type: ignore[union-attr]
                    "manuscript_requests": [
                        mr.to_dict() for mr in seed_data["manuscript_requests"]  # type: ignore[union-attr]
                    ],
                    "financial_records": [
                        fr.to_dict() for fr in seed_data["financial_records"]  # type: ignore[union-attr]
                    ],
                    "ebook_print_logs": [],
                }
            else:
                payload = {
                    "rules": LibraryRules().to_dict(),
                    "members": [],
                    "books": [],
                    "loans": [],
                    "reservations": [],
                    "manuscript_requests": [],
                    "financial_records": [],
                    "ebook_print_logs": [],
                }
            self._write_all(payload)

    def _read_all(self) -> dict[str, Any]:
        try:
            with self.file_path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(f"خطا در خواندن فایل JSON: {exc}") from exc

    def _write_all(self, data: dict[str, Any]) -> None:
        tmp_path = self.file_path.with_suffix(".json.tmp")
        try:
            with tmp_path.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            tmp_path.replace(self.file_path)
        except OSError as exc:
            raise StorageError(f"خطا در نوشتن فایل JSON: {exc}") from exc

    # --- Users (Hardcoded) ---
    def list_users(self) -> list[User]:
        return list(self._hardcoded_users)

    def get_user_by_username(self, username: str) -> User | None:
        return next((u for u in self._hardcoded_users if u.username == username), None)

    def get_user_by_id(self, user_id: str) -> User | None:
        return next((u for u in self._hardcoded_users if u.id == user_id), None)

    def save_user(self, user: User) -> User:
        raise StorageError("در حالت ذخیره‌سازی JSON کاربران هاردکدشده هستند و امکان تغییر رمز وجود ندارد.")

    # --- Rules ---
    def get_rules(self) -> LibraryRules:
        return LibraryRules.from_dict(self._read_all().get("rules", {}))

    def save_rules(self, rules: LibraryRules) -> LibraryRules:
        data = self._read_all()
        data["rules"] = rules.to_dict()
        self._write_all(data)
        return rules

    # --- Helper for list collections ---
    def _upsert(self, key: str, item_dict: dict[str, Any]) -> None:
        data = self._read_all()
        items: list[dict[str, Any]] = data.setdefault(key, [])
        for idx, existing in enumerate(items):
            if existing["id"] == item_dict["id"]:
                items[idx] = item_dict
                self._write_all(data)
                return
        items.append(item_dict)
        self._write_all(data)

    def _delete(self, key: str, item_id: str) -> bool:
        data = self._read_all()
        items: list[dict[str, Any]] = data.get(key, [])
        new_items = [item for item in items if item["id"] != item_id]
        if len(new_items) == len(items):
            return False
        data[key] = new_items
        self._write_all(data)
        return True

    # --- Members ---
    def list_members(self) -> list[Member]:
        return [Member.from_dict(x) for x in self._read_all().get("members", [])]

    def get_member(self, member_id: str) -> Member | None:
        return next((m for m in self.list_members() if m.id == member_id), None)

    def save_member(self, member: Member) -> Member:
        self._upsert("members", member.to_dict())
        return member

    def delete_member(self, member_id: str) -> bool:
        return self._delete("members", member_id)

    # --- Books ---
    def list_books(self) -> list[Book]:
        return [Book.from_dict(x) for x in self._read_all().get("books", [])]

    def get_book(self, book_id: str) -> Book | None:
        return next((b for b in self.list_books() if b.id == book_id), None)

    def save_book(self, book: Book) -> Book:
        self._upsert("books", book.to_dict())
        return book

    def delete_book(self, book_id: str) -> bool:
        return self._delete("books", book_id)

    # --- Loans ---
    def list_loans(self) -> list[Loan]:
        return [Loan.from_dict(x) for x in self._read_all().get("loans", [])]

    def get_loan(self, loan_id: str) -> Loan | None:
        return next((l for l in self.list_loans() if l.id == loan_id), None)

    def save_loan(self, loan: Loan) -> Loan:
        self._upsert("loans", loan.to_dict())
        return loan

    # --- Reservations ---
    def list_reservations(self) -> list[Reservation]:
        return [Reservation.from_dict(x) for x in self._read_all().get("reservations", [])]

    def get_reservation(self, reservation_id: str) -> Reservation | None:
        return next((r for r in self.list_reservations() if r.id == reservation_id), None)

    def save_reservation(self, reservation: Reservation) -> Reservation:
        self._upsert("reservations", reservation.to_dict())
        return reservation

    # --- Manuscript Requests ---
    def list_manuscript_requests(self) -> list[ManuscriptRequest]:
        return [ManuscriptRequest.from_dict(x) for x in self._read_all().get("manuscript_requests", [])]

    def get_manuscript_request(self, request_id: str) -> ManuscriptRequest | None:
        return next((mr for mr in self.list_manuscript_requests() if mr.id == request_id), None)

    def save_manuscript_request(self, request: ManuscriptRequest) -> ManuscriptRequest:
        self._upsert("manuscript_requests", request.to_dict())
        return request

    # --- Financial Records ---
    def list_financial_records(self) -> list[FinancialRecord]:
        return [FinancialRecord.from_dict(x) for x in self._read_all().get("financial_records", [])]

    def get_financial_record(self, record_id: str) -> FinancialRecord | None:
        return next((fr for fr in self.list_financial_records() if fr.id == record_id), None)

    def save_financial_record(self, record: FinancialRecord) -> FinancialRecord:
        self._upsert("financial_records", record.to_dict())
        return record

    # --- E-Book Print Logs ---
    def list_ebook_print_logs(self) -> list[EbookPrintLog]:
        return [EbookPrintLog.from_dict(x) for x in self._read_all().get("ebook_print_logs", [])]

    def save_ebook_print_log(self, log: EbookPrintLog) -> EbookPrintLog:
        self._upsert("ebook_print_logs", log.to_dict())
        return log
