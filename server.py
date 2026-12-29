"""
Seminary Breakfast Signup — small Flask API + static file server.

Public endpoints never return parent contact details.
Signups are stored in data/signups.json on disk.
Admin endpoints require a session after password login.
"""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import threading
import time
from collections import OrderedDict, deque
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SIGNUPS_PATH = DATA_DIR / "signups.json"

# Bentonville West HS 2026–2027 white student instructional Fridays only.
# Keep in sync with agent.md when updating.
AVAILABLE_DATES = [
    "2026-08-21",
    "2026-08-28",
    "2026-09-04",
    "2026-09-11",
    "2026-09-18",
    "2026-09-25",
    "2026-10-02",
    "2026-10-09",
    "2026-10-23",
    "2026-10-30",
    "2026-11-06",
    "2026-11-13",
    "2026-11-20",
    "2026-12-04",
    "2026-12-11",
    "2026-12-18",
    "2027-01-08",
    "2027-01-15",
    "2027-01-22",
    "2027-01-29",
    "2027-02-05",
    "2027-02-12",
    "2027-02-19",
    "2027-02-26",
    "2027-03-05",
    "2027-03-12",
    "2027-03-19",
    "2027-04-02",
    "2027-04-09",
    "2027-04-16",
    "2027-04-30",
    "2027-05-07",
    "2027-05-14",
]

_file_lock = threading.Lock()
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def load_dotenv_file() -> None:
    """Load KEY=VALUE pairs from .env into os.environ (no extra dependency)."""
    env_path = BASE_DIR / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv_file()

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "").strip()
SECRET_KEY = os.environ.get("SECRET_KEY", "").strip() or secrets.token_hex(32)

if not ADMIN_PASSWORD:
    # Dev-friendly default; always set ADMIN_PASSWORD in production.
    ADMIN_PASSWORD = "change-me"
    print(
        "WARNING: ADMIN_PASSWORD is not set. Using temporary default 'change-me'. "
        "Set ADMIN_PASSWORD in .env before deploying."
    )

app = Flask(__name__, static_folder=None)
# Only Caddy, on the same host, proxies requests to this localhost-only app.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
app.secret_key = SECRET_KEY
# Sessions last until browser closes by default; keep simple for a teacher admin.
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Set SESSION_COOKIE_SECURE=1 behind HTTPS in production via env if desired.
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "").lower()
    in ("1", "true", "yes"),
)


class RateLimiter:
    """Bounded, thread-safe sliding-window limiter for a single worker."""

    def __init__(self, limit: int, window: int, message: str, max_clients: int = 10000):
        self.limit = limit
        self.window = window
        self.message = message
        self.max_clients = max_clients
        self.clients = OrderedDict()
        self.overflow = deque()
        self.lock = threading.Lock()
        self.last_cleanup = time.monotonic()

    def _prune(self, entries, now):
        while entries and entries[0] <= now - self.window:
            entries.popleft()

    def consume(self):
        ip = request.remote_addr or "unknown"
        now = time.monotonic()
        with self.lock:
            if now - self.last_cleanup >= 60 or len(self.clients) >= self.max_clients:
                # Avoid scanning the whole table on every request when it is full.
                if now - self.last_cleanup >= 1:
                    for key in list(self.clients):
                        self._prune(self.clients[key], now)
                        if not self.clients[key]:
                            del self.clients[key]
                    self.last_cleanup = now

            entries = self.clients.get(ip)
            if entries is None:
                if len(self.clients) < self.max_clients:
                    entries = deque()
                    self.clients[ip] = entries
                else:
                    # Shared overflow keeps memory bounded without resetting limits.
                    entries = self.overflow
            self._prune(entries, now)
            if len(entries) >= self.limit:
                retry = max(1, math.ceil(entries[0] + self.window - now))
                response = jsonify({"ok": False, "error": self.message})
                response.headers["Retry-After"] = str(retry)
                return None, (response, 429)
            entries.append(now)
            return (entries, now), None

    def release(self, token):
        entries, timestamp = token
        with self.lock:
            try:
                entries.remove(timestamp)
            except ValueError:
                pass


login_limiter = RateLimiter(
    5, 15 * 60, "Too many failed login attempts. Please try again in 15 minutes."
)
signup_limiter = RateLimiter(
    10, 60 * 60, "Too many signup attempts. Please try again later."
)


def ensure_data_file() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SIGNUPS_PATH.exists():
        SIGNUPS_PATH.write_text("{}", encoding="utf-8")


ensure_data_file()


def read_signups() -> dict:
    ensure_data_file()
    with _file_lock:
        try:
            raw = SIGNUPS_PATH.read_text(encoding="utf-8").strip() or "{}"
            data = json.loads(raw)
            if not isinstance(data, dict):
                return {}
            return data
        except (json.JSONDecodeError, OSError):
            return {}


def write_signups(data: dict) -> None:
    ensure_data_file()
    with _file_lock:
        tmp = SIGNUPS_PATH.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        tmp.replace(SIGNUPS_PATH)


def admin_required():
    if not session.get("admin"):
        return jsonify({"ok": False, "error": "Admin login required."}), 401
    return None


# ── Public pages ─────────────────────────────────────────────────────────────


@app.get("/")
def public_page():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/admin")
@app.get("/admin/")
def admin_page():
    return send_from_directory(BASE_DIR, "admin.html")


# ── Public API (no PII) ──────────────────────────────────────────────────────


@app.get("/api/status")
def api_status():
    """Return available Fridays + which dates are taken (no names/contact info)."""
    signups = read_signups()
    taken = sorted(d for d in AVAILABLE_DATES if d in signups)
    return jsonify(
        {
            "availableDates": list(AVAILABLE_DATES),
            "takenDates": taken,
        }
    )


@app.post("/api/signup")
def api_signup():
    """Claim one Friday. Full details written to JSON; response has no extra PII."""
    _, limited = signup_limiter.consume()
    if limited is not None:
        return limited
    body = request.get_json(silent=True) or {}
    date_iso = str(body.get("date") or "").strip()
    parent_name = str(body.get("parentName") or "").strip()
    email = str(body.get("email") or "").strip()
    phone = str(body.get("phone") or "").strip()
    student_name = str(body.get("studentName") or "").strip()
    notes = str(body.get("notes") or "").strip()

    if date_iso not in AVAILABLE_DATES:
        return jsonify(
            {"ok": False, "error": "That date is not an available breakfast Friday."}
        ), 400

    if not parent_name or not email or not student_name:
        return jsonify(
            {"ok": False, "error": "Please fill in all required fields."}
        ), 400

    if not EMAIL_RE.match(email):
        return jsonify({"ok": False, "error": "Please enter a valid email address."}), 400

    # Cap field lengths to keep the JSON file tidy.
    if len(parent_name) > 120 or len(student_name) > 120 or len(email) > 200:
        return jsonify({"ok": False, "error": "One or more fields are too long."}), 400
    if len(phone) > 40 or len(notes) > 1000:
        return jsonify({"ok": False, "error": "One or more fields are too long."}), 400

    signups = read_signups()
    if date_iso in signups:
        return jsonify(
            {
                "ok": False,
                "error": "This Friday was just claimed by someone else. Please pick another date.",
            }
        ), 409

    record = {
        "parentName": parent_name,
        "email": email,
        "phone": phone,
        "studentName": student_name,
        "notes": notes,
        "signedUpAt": datetime.now(timezone.utc).isoformat(),
    }
    signups[date_iso] = record
    write_signups(signups)

    return jsonify({"ok": True, "date": date_iso})


# ── Admin API (full PII; session-protected) ───────────────────────────────────


@app.post("/api/admin/login")
def admin_login():
    # Reserve an attempt atomically so concurrent requests cannot exceed the limit.
    attempt, limited = login_limiter.consume()
    if limited is not None:
        return limited
    body = request.get_json(silent=True) or {}
    if not isinstance(body, dict):
        return jsonify({"ok": False, "error": "Incorrect password."}), 401
    password = str(body.get("password") or "")
    matches = secrets.compare_digest(
        password.encode("utf-8", "surrogatepass"),
        ADMIN_PASSWORD.encode("utf-8", "surrogatepass"),
    )
    if not password or not matches:
        return jsonify({"ok": False, "error": "Incorrect password."}), 401
    login_limiter.release(attempt)
    session.clear()
    session["admin"] = True
    return jsonify({"ok": True})


@app.post("/api/admin/logout")
def admin_logout():
    session.clear()
    return jsonify({"ok": True})


@app.get("/api/admin/me")
def admin_me():
    return jsonify({"ok": True, "admin": bool(session.get("admin"))})


@app.get("/api/admin/signups")
def admin_signups():
    denied = admin_required()
    if denied:
        return denied

    signups = read_signups()
    rows = []
    for date_iso in AVAILABLE_DATES:
        entry = signups.get(date_iso)
        if entry:
            rows.append(
                {
                    "date": date_iso,
                    "status": "taken",
                    "parentName": entry.get("parentName") or "",
                    "email": entry.get("email") or "",
                    "phone": entry.get("phone") or "",
                    "studentName": entry.get("studentName") or "",
                    "notes": entry.get("notes") or "",
                    "signedUpAt": entry.get("signedUpAt") or "",
                }
            )
        else:
            rows.append(
                {
                    "date": date_iso,
                    "status": "available",
                    "parentName": "",
                    "email": "",
                    "phone": "",
                    "studentName": "",
                    "notes": "",
                    "signedUpAt": "",
                }
            )
    return jsonify({"ok": True, "rows": rows})


@app.delete("/api/admin/signups/<date_iso>")
def admin_clear_signup(date_iso: str):
    """Free a date (e.g. parent cancelled). Admin only."""
    denied = admin_required()
    if denied:
        return denied

    if date_iso not in AVAILABLE_DATES:
        return jsonify({"ok": False, "error": "Unknown date."}), 400

    signups = read_signups()
    if date_iso not in signups:
        return jsonify({"ok": False, "error": "That date is already open."}), 404

    del signups[date_iso]
    write_signups(signups)
    return jsonify({"ok": True, "date": date_iso})


if __name__ == "__main__":
    ensure_data_file()
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "").lower() in ("1", "true", "yes")
    print(f"Seminary breakfast signup listening on http://{host}:{port}")
    print(f"  Public:  http://{host}:{port}/")
    print(f"  Admin:   http://{host}:{port}/admin")
    print(f"  Data:    {SIGNUPS_PATH}")
    app.run(host=host, port=port, debug=debug)
