"""HTTP-сервер «Паяльник» v2: лендинг-воронка + записи + админка. Python stdlib + SQLite."""
import argparse
import hmac
import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import service

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/booking": ("booking.html", "text/html; charset=utf-8"),
    "/booking.html": ("booking.html", "text/html; charset=utf-8"),
    "/admin": ("admin.html", "text/html; charset=utf-8"),
    "/admin.html": ("admin.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/landing.js": ("landing.js", "text/javascript; charset=utf-8"),
    "/booking.js": ("booking.js", "text/javascript; charset=utf-8"),
    "/admin.js": ("admin.js", "text/javascript; charset=utf-8"),
}


def make_server(host="127.0.0.1", port=8795, data_dir=None):
    data_path = Path(data_dir or (ROOT / "runtime"))
    data_path.mkdir(parents=True, exist_ok=True)
    db_path = data_path / "portal.sqlite3"

    setup = service.connect(db_path)
    service.init_db(setup)
    setup.close()

    admin_password = os.environ.get("ADMIN_PASSWORD", "training-admin")
    sessions = set()
    lock = threading.Lock()
    origin = f"http://127.0.0.1:{port}"
    authority = f"127.0.0.1:{port}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, data, mime="application/json; charset=utf-8", extra_headers=None):
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8") if isinstance(data, (dict, list)) else data
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'")
            for k, v in (extra_headers or []):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def cookie_token(self):
            raw = self.headers.get("Cookie", "")
            for part in raw.split(";"):
                if "=" in part:
                    k, v = part.split("=", 1)
                    if k.strip() == "admin_session":
                        return v.strip()
            return None

        def is_admin(self):
            tok = self.cookie_token()
            return bool(tok) and tok in sessions

        def check_host(self):
            if self.headers.get("Host") != authority:
                self.send(403, {"error": "Откройте точный локальный адрес из терминала."})
                return False
            return True

        def read_json(self):
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16_384:
                raise ValueError("Неверный размер запроса.")
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                raise ValueError("Ожидается JSON.")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError("Неверный формат запроса.")
            return body

        def with_db(self, fn):
            con = service.connect(db_path)
            try:
                with lock:
                    return fn(con)
            finally:
                con.close()

        def do_GET(self):
            if not self.check_host():
                return
            path = urlsplit(self.path).path
            if path == "/api/health":
                self.send(200, {"ok": True, "mode": "local-training", "version": 2})
                return
            if path == "/api/slots":
                self.send(200, {"slots": self.with_db(service.list_slots)})
                return
            if path == "/api/services":
                self.send(200, {"services": [{"id": k, **v} for k, v in service.SERVICES.items()]})
                return
            if path == "/api/leads":
                if not self.is_admin():
                    self.send(401, {"error": "Нужен вход администратора."})
                    return
                self.send(200, {"leads": self.with_db(service.list_leads)})
                return
            if path == "/api/bookings":
                if not self.is_admin():
                    self.send(401, {"error": "Нужен вход администратора."})
                    return
                self.send(200, {"bookings": self.with_db(service.list_all_bookings)})
                return
            if path.startswith("/api/slots/") and path.endswith("/bookings"):
                if not self.is_admin():
                    self.send(401, {"error": "Нужен вход администратора."})
                    return
                try:
                    slot_id = int(path.split("/")[3])
                except (IndexError, ValueError):
                    self.send(400, {"error": "Неверный номер занятия."})
                    return
                self.send(200, {"bookings": self.with_db(lambda c: service.list_slot_bookings(c, slot_id))})
                return
            if path in STATIC:
                fname, mime = STATIC[path]
                file = WEB / fname
                if not file.is_file():
                    self.send(404, {"error": "Страница не найдена."})
                    return
                self.send(200, file.read_bytes(), mime)
                return
            self.send(404, {"error": "Страница не найдена."})

        def do_POST(self):
            if not self.check_host():
                return
            path = urlsplit(self.path).path
            if self.headers.get("Origin") != origin:
                self.send(403, {"error": "Действие разрешено только из локального приложения."})
                return
            try:
                if path == "/api/admin/login":
                    body = self.read_json()
                    password = body.get("password", "")
                    if isinstance(password, str) and hmac.compare_digest(password, admin_password):
                        token = secrets.token_urlsafe(24)
                        sessions.add(token)
                        self.send(200, {"ok": True},
                                  extra_headers=[("Set-Cookie",
                                                  f"admin_session={token}; HttpOnly; SameSite=Strict; Path=/")])
                    else:
                        self.send(401, {"error": "Неверный пароль администратора."})
                    return
                if path == "/api/admin/logout":
                    tok = self.cookie_token()
                    if tok in sessions:
                        sessions.discard(tok)
                    self.send(200, {"ok": True},
                              extra_headers=[("Set-Cookie", "admin_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")])
                    return
                if path == "/api/bookings":
                    body = self.read_json()
                    bid = self.with_db(lambda c: service.book(c, body.get("slot_id"), body.get("name"), body.get("contact")))
                    slots = self.with_db(service.list_slots)
                    slot = next((s for s in slots if s["id"] == body.get("slot_id")), None)
                    self.send(201, {"booking_id": bid, "slot": slot})
                    return
                if path == "/api/leads":
                    body = self.read_json()
                    lid = self.with_db(lambda c: service.create_lead(c, body.get("service_id"), body.get("name"), body.get("contact")))
                    self.send(201, {"lead_id": lid})
                    return
                if path.startswith("/api/bookings/") and path.endswith("/cancel"):
                    if not self.is_admin():
                        self.send(401, {"error": "Нужен вход администратора."})
                        return
                    try:
                        bid = int(path.split("/")[3])
                    except (IndexError, ValueError):
                        self.send(400, {"error": "Неверный номер записи."})
                        return
                    self.with_db(lambda c: service.cancel_booking(c, bid))
                    self.send(200, {"ok": True})
                    return
                self.send(404, {"error": "Действие не найдено."})
            except service.SlotFull as e:
                self.send(409, {"error": str(e)})
            except service.ValidationError as e:
                payload = {"error": str(e)}
                if e.field:
                    payload["field"] = e.field
                self.send(400, payload)
            except service.NotFound as e:
                self.send(404, {"error": str(e)})
            except (ValueError, json.JSONDecodeError):
                self.send(400, {"error": "Проверьте данные формы."})
            except OSError:
                self.send(500, {"error": "Не удалось сохранить данные. Проверьте папку runtime."})

    return ThreadingHTTPServer((host, port), Handler)


def main():
    p = argparse.ArgumentParser(description="Паяльник v2: лендинг-воронка + записи")
    p.add_argument("--port", type=int, default=8795)
    p.add_argument("--data-dir", type=Path)
    a = p.parse_args()
    if not 1024 <= a.port <= 65535:
        p.error("Порт должен быть 1024–65535.")
    try:
        server = make_server("127.0.0.1", a.port, a.data_dir)
    except OSError:
        p.error("Порт занят. Запустите с --port 8796.")
    print(f"Паяльник v2: http://127.0.0.1:{a.port}", flush=True)
    print(f"Запись на занятие: http://127.0.0.1:{a.port}/booking   Админка: /admin", flush=True)
    print("Остановка: Ctrl+C. Пароль админки — переменная ADMIN_PASSWORD (по умолчанию training-admin).", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
