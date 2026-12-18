"""موتور API مستقل از فریم‌ورک برای نسخه وب؛ قابل اتصال به stdlib، Flask و Django."""

from __future__ import annotations

import base64
import secrets
from typing import Any

from core import AuthService, LibraryService, create_repository
from core.exceptions import AuthenticationError, AuthorizationError, LibraryError, ValidationError
from core.models.entities import BookType, DamageLevel, FinanceType, MemberStatus, User


class LibraryApiRouter:
    """مسیریاب واحد API که درخواست‌های JSON را به هسته مشترک core متصل می‌کند."""

    def __init__(self, default_storage: str = "memory") -> None:
        self.default_storage = default_storage
        self._repos: dict[str, tuple[Any, AuthService, LibraryService]] = {}
        # نگهداری نشست‌های فعال: token -> (storage_type, user_id)
        self._sessions: dict[str, tuple[str, str]] = {}

    def _get_stack(self, storage_type: str) -> tuple[Any, AuthService, LibraryService]:
        key = (storage_type or self.default_storage).strip().lower()
        if key not in self._repos:
            repo = create_repository(key, seed=True)
            self._repos[key] = (repo, AuthService(repo), LibraryService(repo))
        return self._repos[key]

    def _get_session_actor(self, token: str | None) -> tuple[str, User, AuthService, LibraryService]:
        if not token or token not in self._sessions:
            raise AuthenticationError("نشست کاربری نامعتبر است؛ لطفاً دوباره وارد شوید.")
        storage_type, user_id = self._sessions[token]
        _, auth, svc = self._get_stack(storage_type)
        user = auth.repo.get_user_by_id(user_id)
        if user is None:
            raise AuthenticationError("کاربر یافت نشد.")
        return storage_type, user, auth, svc

    def handle(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        query: dict[str, str] | None = None,
        token: str | None = None,
    ) -> tuple[int, dict[str, Any]]:
        """پردازش یکپارچه درخواست HTTP و بازگرداندن (کد وضعیت، پاسخ JSON)."""
        body = body or {}
        query = query or {}
        try:
            # --- احراز هویت ---
            if method == "POST" and path == "/api/login":
                storage = str(body.get("storage", self.default_storage))
                repo, auth, _ = self._get_stack(storage)
                user = auth.login(str(body.get("username", "")), str(body.get("password", "")))
                new_token = secrets.token_hex(16)
                self._sessions[new_token] = (repo.storage_name, user.id)
                return 200, {
                    "token": new_token,
                    "storage": repo.storage_name,
                    "supports_password_change": repo.supports_password_change,
                    "user": user.to_safe_dict(),
                }

            if method == "POST" and path == "/api/logout":
                if token:
                    self._sessions.pop(token, None)
                return 200, {"ok": True}

            if method == "GET" and path == "/api/health":
                return 200, {"status": "ok"}

            # از اینجا به بعد تمام مسیرها نیازمند نشست معتبر هستند
            storage, actor, auth, svc = self._get_session_actor(token)

            if method == "POST" and path == "/api/change-password":
                auth.change_password(
                    actor,
                    str(body.get("old_password", "")),
                    str(body.get("new_password", "")),
                )
                return 200, {"ok": True, "message": "رمز عبور با موفقیت تغییر یافت."}

            # --- کتاب‌ها ---
            if method == "GET" and path == "/api/books":
                only_avail = query.get("only_available", "").lower() == "true"
                books = svc.search_books(
                    query=query.get("q") or None,
                    title=query.get("title") or None,
                    author=query.get("author") or None,
                    category=query.get("category") or None,
                    isbn=query.get("isbn") or None,
                    book_type=query.get("book_type") or None,
                    only_available=only_avail,
                )
                return 200, {"items": [b.to_dict() for b in books]}

            if method == "POST" and path == "/api/books":
                btype = BookType(body.get("book_type", "standard"))
                volumes = body.get("volumes")
                if isinstance(volumes, dict):
                    volumes = {int(k): int(v) for k, v in volumes.items()}
                book = svc.add_book(
                    actor,
                    isbn=str(body.get("isbn", "")),
                    title=str(body.get("title", "")),
                    author=str(body.get("author", "")),
                    publisher=str(body.get("publisher", "")),
                    year=int(body.get("year", 1403)),
                    category=str(body.get("category", "عمومی")),
                    book_type=btype,
                    price=float(body.get("price", 300000)),
                    total_copies=int(body.get("total_copies", 1)),
                    volumes=volumes,
                    is_rare=bool(body.get("is_rare", False)),
                    ebook_pages=body.get("ebook_pages"),
                    shelf_location=str(body.get("shelf_location", "A-01")),
                    description=str(body.get("description", "")),
                )
                return 201, {"item": book.to_dict()}

            # --- اعضا ---
            if method == "GET" and path == "/api/members":
                is_active_raw = query.get("is_active")
                is_active = (
                    True if is_active_raw == "true" else (False if is_active_raw == "false" else None)
                )
                members = svc.search_members(
                    actor,
                    query=query.get("q") or None,
                    full_name=query.get("full_name") or None,
                    member_code=query.get("member_code") or None,
                    national_id=query.get("national_id") or None,
                    phone=query.get("phone") or None,
                    is_active=is_active,
                )
                return 200, {"items": [m.to_dict() for m in members]}

            if method == "POST" and path == "/api/members":
                mem, fin = svc.register_member(
                    actor,
                    full_name=str(body.get("full_name", "")),
                    national_id=str(body.get("national_id", "")),
                    phone=str(body.get("phone", "")),
                    email=str(body.get("email", "")),
                    paid_immediately=bool(body.get("paid_immediately", False)),
                )
                return 201, {"member": mem.to_dict(), "financial_record": fin.to_dict()}

            if method == "POST" and path == "/api/members/renew":
                mem, fin = svc.renew_membership(
                    actor,
                    member_id=str(body.get("member_id", "")),
                    paid_immediately=bool(body.get("paid_immediately", True)),
                )
                return 200, {"member": mem.to_dict(), "financial_record": fin.to_dict()}

            if method == "POST" and path == "/api/members/restrict":
                mem = svc.set_member_restriction(
                    actor,
                    member_id=str(body.get("member_id", "")),
                    status=MemberStatus(body.get("status", "active")),
                    reason=str(body.get("reason", "")),
                    reset_violations=bool(body.get("reset_violations", False)),
                )
                return 200, {"member": mem.to_dict()}

            if method == "POST" and path == "/api/members/auto-audit":
                updated = svc.run_auto_restriction_audit(actor)
                return 200, {"items": [m.to_dict() for m in updated]}

            # --- امانت و تحویل ---
            if method == "GET" and path == "/api/loans":
                vol = int(query["volume_number"]) if query.get("volume_number") else None
                loans = svc.search_loans(
                    actor,
                    query=query.get("q") or None,
                    member_id=query.get("member_id") or None,
                    book_id=query.get("book_id") or None,
                    status=query.get("status") or None,
                    volume_number=vol,
                )
                return 200, {"items": [l.to_dict() for l in loans]}

            if method == "POST" and path == "/api/loans/borrow":
                vol_val = body.get("volume_number")
                loan = svc.borrow_book(
                    actor,
                    book_id=str(body.get("book_id", "")),
                    member_id=body.get("member_id") or None,
                    volume_number=int(vol_val) if vol_val not in (None, "") else None,
                )
                return 201, {"item": loan.to_dict()}

            if method == "POST" and path == "/api/loans/return":
                res = svc.return_book(
                    actor,
                    loan_id=str(body.get("loan_id", "")),
                    damage_level=DamageLevel(body.get("damage_level", "none")),
                )
                return 200, {
                    "loan": res["loan"].to_dict(),  # type: ignore[union-attr]
                    "overdue_days": res["overdue_days"],
                    "late_fine": res["late_fine"],
                    "damage_fee": res["damage_fee"],
                }

            if method == "POST" and path == "/api/reservations":
                vol_val = body.get("volume_number")
                res, fin = svc.reserve_book(
                    actor,
                    book_id=str(body.get("book_id", "")),
                    member_id=body.get("member_id") or None,
                    volume_number=int(vol_val) if vol_val not in (None, "") else None,
                )
                return 201, {"reservation": res.to_dict(), "financial_record": fin.to_dict()}

            # --- نسخ خطی ---
            if method == "GET" and path == "/api/manuscripts":
                return 200, {"items": [m.to_dict() for m in svc.list_manuscript_requests(actor)]}

            if method == "POST" and path == "/api/manuscripts/request":
                req = svc.request_manuscript(
                    actor,
                    book_id=str(body.get("book_id", "")),
                    member_id=body.get("member_id") or None,
                    notes=str(body.get("notes", "")),
                )
                return 201, {"item": req.to_dict()}

            if method == "POST" and path == "/api/manuscripts/schedule":
                req = svc.approve_and_schedule_manuscript(
                    actor,
                    request_id=str(body.get("request_id", "")),
                    appointment_date=str(body.get("appointment_date", "")),
                    appointment_slot=str(body.get("appointment_slot", "")),
                    reading_hall=str(body.get("reading_hall", "سالن مطالعه نسخ خطی (طبقه ۲)")),
                )
                return 200, {"item": req.to_dict()}

            if method == "POST" and path == "/api/manuscripts/complete":
                req, fin = svc.complete_manuscript_visit(
                    actor,
                    request_id=str(body.get("request_id", "")),
                    damage_level=DamageLevel(body.get("damage_level", "none")),
                )
                return 200, {
                    "item": req.to_dict(),
                    "financial_record": fin.to_dict() if fin else None,
                }

            # --- کتاب‌های الکترونیکی (فقط نسخه وب) ---
            if method == "GET" and path.startswith("/api/ebooks/"):
                book_id = path.split("/api/ebooks/", 1)[1]
                return 200, svc.read_ebook(book_id)

            if method == "POST" and path == "/api/ebooks/print":
                res = svc.simulate_ebook_print(
                    actor,
                    book_id=str(body.get("book_id", "")),
                    visit_session_id=str(body.get("visit_session_id", "")),
                    page_selection=str(body.get("page_selection", "")),
                )
                return 200, res

            # --- امور مالی ---
            if method == "GET" and path == "/api/finance":
                paid_raw = query.get("is_paid")
                is_paid = True if paid_raw == "true" else (False if paid_raw == "false" else None)
                recs = svc.search_financial_records(
                    actor,
                    query=query.get("q") or None,
                    member_id=query.get("member_id") or None,
                    record_type=query.get("record_type") or None,
                    is_paid=is_paid,
                )
                return 200, {"items": [r.to_dict() for r in recs]}

            if method == "POST" and path == "/api/finance/pay":
                rec = svc.mark_financial_record_paid(actor, str(body.get("record_id", "")))
                return 200, {"item": rec.to_dict()}

            if method == "POST" and path == "/api/finance/create":
                rec = svc.create_manual_financial_record(
                    actor,
                    member_id=str(body.get("member_id", "")),
                    record_type=FinanceType(body.get("record_type", "late_fine")),
                    amount=float(body.get("amount", 0)),
                    description=str(body.get("description", "")),
                    is_paid=bool(body.get("is_paid", False)),
                )
                return 201, {"item": rec.to_dict()}

            # --- قوانین و داشبورد مدیر ---
            if method == "GET" and path == "/api/rules":
                return 200, {"rules": svc.get_rules().to_dict()}

            if method == "POST" and path == "/api/rules":
                updated = svc.update_rules(actor, **body)
                return 200, {"rules": updated.to_dict()}

            if method == "GET" and path == "/api/dashboard":
                return 200, {"stats": svc.get_dashboard_stats(actor)}

            if method == "GET" and path == "/api/reports/export":
                filename, mime, content = svc.export_report(
                    actor,
                    report_type=query.get("report", "books"),
                    fmt=query.get("format", "xls"),
                )
                return 200, {
                    "filename": filename,
                    "mime": mime,
                    "content_base64": base64.b64encode(content).decode("ascii"),
                }

            return 404, {"error": "مسیر API یافت نشد."}
        except AuthenticationError as exc:
            return 401, {"error": exc.message, "code": exc.code}
        except AuthorizationError as exc:
            return 403, {"error": exc.message, "code": exc.code}
        except ValidationError as exc:
            return 400, {"error": exc.message, "code": exc.code}
        except LibraryError as exc:
            return 422, {"error": exc.message, "code": exc.code}
        except (ValueError, KeyError) as exc:
            return 400, {"error": f"داده ورودی نامعتبر است: {exc}"}
