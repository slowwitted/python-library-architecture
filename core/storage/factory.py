"""کارخانه ساخت مخزن داده بر اساس نوع ذخیره‌سازی انتخابی کاربر."""

from __future__ import annotations

from pathlib import Path

from core.exceptions import ValidationError
from core.storage.base import LibraryRepository
from core.storage.json_repo import JsonRepository
from core.storage.memory_repo import MemoryRepository
from core.storage.sqlite_repo import SqliteRepository


def create_repository(
    storage_type: str = "memory",
    path: str | Path | None = None,
    seed: bool = True,
) -> LibraryRepository:
    """ایجاد و بازگرداندن مخزن داده با استفاده از match/case (پایتون 3.10+)."""
    match storage_type.strip().lower():
        case "memory":
            return MemoryRepository(seed=seed)
        case "json":
            target = path or Path("data/library_data.json")
            return JsonRepository(file_path=target, seed=seed)
        case "sqlite":
            target = path or Path("data/library.db")
            return SqliteRepository(db_path=target, seed=seed)
        case _:
            raise ValidationError(
                f"نوع ذخیره‌سازی نامعتبر است: '{storage_type}'. گزینه‌های مجاز: memory, json, sqlite"
            )
