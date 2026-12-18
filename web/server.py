"""راه‌انداز سرور وب با قابلیت انتخاب موتور بک‌اند (stdlib, flask, django) از فایل config.json یا آرگومان."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from web.api import LibraryApiRouter

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"
CONFIG_PATH = WEB_DIR / "config.json"


def load_web_config() -> dict[str, Any]:
    """خواندن تنظیمات بک‌اند وب از web/config.json."""
    default_cfg = {
        "backend": "stdlib",
        "host": "127.0.0.1",
        "port": 8000,
        "default_storage": "memory",
    }
    if CONFIG_PATH.exists():
        try:
            default_cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            pass
    return default_cfg


def create_stdlib_server(
    host: str,
    port: int,
    router: LibraryApiRouter,
) -> ThreadingHTTPServer:
    """ساخت سرور استاندارد پایتون (http.server) بدون هیچ وابستگی خارجی."""

    class LibraryRequestHandler(BaseHTTPRequestHandler):
        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _serve_static(self, rel_path: str) -> None:
            clean = "index.html" if rel_path in ("", "/") else rel_path.lstrip("/")
            target = (STATIC_DIR / clean).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self.send_error(404, "File not found")
                return
            mime, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _handle_api(self, method: str) -> None:
            parsed = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            length = int(self.headers.get("Content-Length", "0") or "0")
            body: dict[str, Any] = {}
            if length > 0:
                raw_body = self.rfile.read(length).decode("utf-8")
                try:
                    body = json.loads(raw_body) if raw_body.strip() else {}
                except json.JSONDecodeError:
                    self._send_json(400, {"error": "بدنه JSON نامعتبر است."})
                    return
            token = self.headers.get("X-Auth-Token")
            status, payload = router.handle(method, parsed.path, body=body, query=query, token=token)
            self._send_json(status, payload)

        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/api/"):
                self._handle_api("GET")
            else:
                self._serve_static(urlparse(self.path).path)

        def do_POST(self) -> None:  # noqa: N802
            if self.path.startswith("/api/"):
                self._handle_api("POST")
            else:
                self.send_error(405, "Method Not Allowed")

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # جلوگیری از شلوغ شدن خروجی تست‌ها
            if os.environ.get("LIBRARY_WEB_QUIET") != "1":
                super().log_message(format, *args)

    return ThreadingHTTPServer((host, port), LibraryRequestHandler)


def run_flask_backend(host: str, port: int, router: LibraryApiRouter) -> None:
    """آداپتور اجرای همان API و فایل‌های استاتیک روی فریم‌ورک Flask (در صورت نصب بودن)."""
    try:
        from flask import Flask, jsonify, request, send_from_directory  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "بسته Flask نصب نیست. برای استفاده از موتور flask دستور 'pip install flask' را اجرا کنید "
            "یا backend را در web/config.json روی 'stdlib' قرار دهید."
        ) from exc

    app = Flask(__name__, static_folder=str(STATIC_DIR))

    @app.route("/")
    def index():
        return send_from_directory(str(STATIC_DIR), "index.html")

    @app.route("/<path:filename>")
    def static_files(filename: str):
        return send_from_directory(str(STATIC_DIR), filename)

    @app.route("/api/<path:subpath>", methods=["GET", "POST"])
    def api_proxy(subpath: str):
        body = request.get_json(silent=True) or {}
        query = dict(request.args)
        token = request.headers.get("X-Auth-Token")
        status, payload = router.handle(request.method, f"/api/{subpath}", body=body, query=query, token=token)
        return jsonify(payload), status

    print(f"[Library Web] Starting FLASK server at http://{host}:{port}")
    app.run(host=host, port=port, debug=False)


def run_django_backend(host: str, port: int, router: LibraryApiRouter) -> None:
    """آداپتور اجرای همان API و فایل‌های استاتیک روی Django (در صورت نصب بودن)."""
    try:
        from django.conf import settings  # type: ignore[import-not-found]
        from django.core.management import execute_from_command_line  # type: ignore[import-not-found]
        from django.http import HttpResponse, JsonResponse  # type: ignore[import-not-found]
        from django.urls import re_path  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "بسته Django نصب نیست. برای استفاده از موتور django دستور 'pip install django' را اجرا کنید "
            "یا backend را در web/config.json روی 'stdlib' قرار دهید."
        ) from exc

    def api_view(request, subpath: str = ""):
        body = json.loads(request.body.decode("utf-8")) if request.body else {}
        query = dict(request.GET.items())
        token = request.headers.get("X-Auth-Token")
        status, payload = router.handle(request.method, f"/api/{subpath}", body=body, query=query, token=token)
        return JsonResponse(payload, status=status)

    def static_view(_request, filename: str = "index.html"):
        target = (STATIC_DIR / (filename or "index.html")).resolve()
        if not target.is_file():
            return HttpResponse("Not Found", status=404)
        mime, _ = mimetypes.guess_type(str(target))
        return HttpResponse(target.read_bytes(), content_type=mime or "application/octet-stream")

    if not settings.configured:
        settings.configure(
            DEBUG=False,
            SECRET_KEY="library-django-adapter-key",
            ALLOWED_HOSTS=["*"],
            ROOT_URLCONF=[
                re_path(r"^api/(?P<subpath>.*)$", api_view),
                re_path(r"^(?P<filename>.*)$", static_view),
            ],
        )

    print(f"[Library Web] Starting DJANGO server at http://{host}:{port}")
    execute_from_command_line(["manage.py", "runserver", f"{host}:{port}", "--noreload"])


def main() -> None:
    cfg = load_web_config()
    parser = argparse.ArgumentParser(description="Library Web Server (stdlib / flask / django)")
    parser.add_argument("--backend", choices=["stdlib", "flask", "django"], default=os.environ.get("LIBRARY_WEB_BACKEND", cfg["backend"]))
    parser.add_argument("--host", default=cfg["host"])
    parser.add_argument("--port", type=int, default=int(cfg["port"]))
    parser.add_argument("--storage", choices=["memory", "json", "sqlite"], default=cfg["default_storage"])
    args = parser.parse_args()

    router = LibraryApiRouter(default_storage=args.storage)
    if args.backend == "flask":
        run_flask_backend(args.host, args.port, router)
    elif args.backend == "django":
        run_django_backend(args.host, args.port, router)
    else:
        server = create_stdlib_server(args.host, args.port, router)
        print(f"[Library Web] Starting STDLIB (http.server) at http://{args.host}:{args.port} (storage={args.storage})")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")
            server.server_close()


if __name__ == "__main__":
    main()
