"""نقطه ورود یکپارچه هسته (core) برای تمام پلتفرم‌ها."""

from core.services.auth_service import AuthService
from core.services.library_service import LibraryService
from core.storage.factory import create_repository

__all__ = ["AuthService", "LibraryService", "create_repository"]
