# Seminary Breakfast Signup — Project Context

Permanent context for this project. Read this file at the start of any new coding session so you do not need the full history restated.

---

## Purpose and background

The teacher runs **early-morning LDS seminary** for students at **Bentonville West High School** (Bentonville, Arkansas area).

Parents sign up to **bring breakfast for the class on Fridays**. This app is a simple signup board: pick an open Friday, enter contact info, and claim that date so only one family brings food that day.

Audience: parents/guardians (phones and desktops). Tone should stay **clean, professional, and family-friendly**.

**Privacy:** The public page only shows whether a Friday is **Available** or **Taken**. Parent names, emails, phones, students, and notes are **admin-only**.

---

## Business rules (must enforce)

| Rule | Detail |
|------|--------|
| Day of week | Breakfast is **only on Fridays**. |
| Date range | **August 21, 2026 → May 14, 2027**. |
| Capacity | **One parent/family per Friday**. Once claimed, the date is taken. |
| Calendar filter | Only Fridays that are **white (regular student instructional days)** on the official Bentonville West High School **2026–2027** calendar. |
| Non-student days | Holidays, breaks, Teacher Workday (TWD), Staff Development (SD), Virtual TWD, and any other non-student day are **unavailable**. |
| School year note | First day of school was **August 11, 2026**; breakfast signups begin **August 21, 2026**. |
| Public data | Public API/UI must **not** expose PII — only taken vs available. |

Do **not** invent extra Fridays. Only offer the hard-coded list below.

---

## Available Fridays (hard-coded — exact list)

These are the only dates that may appear as signup options:

```
2026-08-21
2026-08-28
2026-09-04
2026-09-11
2026-09-18
2026-09-25
2026-10-02
2026-10-09
2026-10-23
2026-10-30
2026-11-06
2026-11-13
2026-11-20
2026-12-04
2026-12-11
2026-12-18
2027-01-08
2027-01-15
2027-01-22
2027-01-29
2027-02-05
2027-02-12
2027-02-19
2027-02-26
2027-03-05
2027-03-12
2027-03-19
2027-04-02
2027-04-09
2027-04-16
2027-04-30
2027-05-07
2027-05-14
```

**Count:** 33 Fridays.

**Source of truth in code:** `AVAILABLE_DATES` in `server.py` (served to the public UI via `GET /api/status`).

---

## Known excluded Fridays (reference only — do not offer)

| Date | Reason |
|------|--------|
| 2026-10-16 | SD / Virtual TWD |
| 2026-11-27 | Thanksgiving Break |
| 2027-01-01 | Holiday |
| 2027-03-26 | Spring Break |
| 2027-04-23 | Staff Development |

---

## Current tech decisions

| Choice | Decision |
|--------|----------|
| Backend | **Python 3 + Flask** (`server.py`) |
| Storage | **`data/signups.json`** on the VPS (not in git) |
| Public UI | `index.html` — Tailwind CDN, vanilla JS |
| Admin UI | `admin.html` — password login, spreadsheet-style roster |
| Hosting target | Teacher’s **VPS** (Python 3.11 available) |
| Secrets | `.env` with `ADMIN_PASSWORD` + `SECRET_KEY` (never commit) |

### Privacy model

| Surface | What is visible |
|---------|-----------------|
| Public `/` | Date list; **Available** or **Taken** only |
| `GET /api/status` | `availableDates` + `takenDates` — **no names** |
| `POST /api/signup` | Accepts full form; response is `{ ok, date }` only |
| Admin `/admin` | Full roster after password: parent, student, email, phone, notes |
| `data/signups.json` | Full records on disk; file permissions + not in git |

### Signup JSON shape (`data/signups.json`)

```json
{
  "2026-08-21": {
    "parentName": "Jane Doe",
    "email": "jane@example.com",
    "phone": "479-555-0100",
    "studentName": "Alex Doe",
    "notes": "muffins and juice",
    "signedUpAt": "2026-08-15T14:22:00.000Z"
  }
}
```

### API summary

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/api/status` | Public | Dates + which are taken |
| POST | `/api/signup` | Public | Claim a Friday |
| POST | `/api/admin/login` | Password body | Start admin session |
| POST | `/api/admin/logout` | Session | End admin session |
| GET | `/api/admin/me` | Session | Is admin logged in? |
| GET | `/api/admin/signups` | Admin session | Full roster rows |
| DELETE | `/api/admin/signups/<date>` | Admin session | Clear a date (cancellation) |

### Signup form fields

| Field | Required |
|-------|----------|
| Parent/Guardian full name | Yes |
| Email | Yes |
| Phone | No |
| Student’s name | Yes |
| Notes / what you plan to bring | No |

---

## File map

```
breakfast_signup/
├── server.py           # Flask app + AVAILABLE_DATES + JSON storage
├── index.html          # Public signup page
├── admin.html          # Password-protected roster
├── requirements.txt    # flask
├── .env.example        # Template for secrets
├── .gitignore
├── data/
│   ├── .gitkeep
│   └── signups.json    # Created at runtime; gitignored
└── agent.md            # This document
```

GitHub: `https://github.com/blaircan/breakfast_signup.git`

---

## How to update available dates later

1. Confirm against the official Bentonville West HS calendar (white student days; Fridays only).
2. Update `AVAILABLE_DATES` in **`server.py`**.
3. Update the lists in **this** `agent.md`.
4. Restart the Flask process on the VPS.
5. Do **not** auto-generate Fridays from a range.

Signups for removed dates remain in `signups.json` but no longer appear in the UI. Clear them via admin or edit the JSON if needed.

---

## Local development

```bash
cd breakfast_signup
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux:   source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # or: cp .env.example .env
# Edit .env — set ADMIN_PASSWORD and SECRET_KEY
python server.py
```

- Public: http://127.0.0.1:5000/
- Admin:  http://127.0.0.1:5000/admin

Default if `ADMIN_PASSWORD` unset: `change-me` (prints a warning). Always set a real password on the VPS.

---

## VPS deploy (low-tech checklist)

Do this once on the server (adjust paths/user to match your box).

### 1. Clone and install

```bash
cd /var/www   # or your preferred app directory
git clone https://github.com/blaircan/breakfast_signup.git
cd breakfast_signup
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Secrets

```bash
cp .env.example .env
nano .env   # set ADMIN_PASSWORD and SECRET_KEY
```

Generate a secret key:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Set `SESSION_COOKIE_SECURE=1` when the site is on HTTPS.

### 3. Data directory

```bash
mkdir -p data
# Ensure the user that runs Flask can write data/signups.json
chmod 700 data
```

### 4. Run behind nginx (recommended)

Keep Flask on localhost only:

```bash
# .env
HOST=127.0.0.1
PORT=5000
```

Example **systemd** unit `/etc/systemd/system/breakfast-signup.service`:

```ini
[Unit]
Description=Seminary Breakfast Signup
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/breakfast_signup
EnvironmentFile=/var/www/breakfast_signup/.env
ExecStart=/var/www/breakfast_signup/.venv/bin/python server.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now breakfast-signup
```

Example **nginx** location (use your real domain):

```nginx
server {
    server_name breakfast.example.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Then obtain TLS (e.g. Certbot) and set `SESSION_COOKIE_SECURE=1`.

### 5. After code updates

```bash
cd /var/www/breakfast_signup
git pull
source .venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart breakfast-signup
```

### 6. Backups

Copy `data/signups.json` periodically (that file is the entire roster).

---

## How the teacher views signups

1. Open `https://your-domain/admin` (bookmark it; not linked from the public page).
2. Enter `ADMIN_PASSWORD`.
3. See a line-by-line / spreadsheet-style list of every Friday with parent, student, email, phone, notes.
4. Use **Clear** if a family cancels so the date opens again.
5. Use **Refresh** to reload after new signups.

---

## Suggested future improvements

1. Email the teacher on each new signup.
2. Optional “export CSV” button on admin.
3. Rate-limit `POST /api/signup` if spam appears.
4. Production WSGI (gunicorn) instead of Flask’s built-in server for higher traffic (optional for this tiny app).
5. Two-factor or IP allowlist for `/admin` if desired.

---

## Important constraints for agents

- Public surfaces must **never** leak signup PII.
- Keep `data/signups.json` and `.env` out of git.
- Do not invent calendar dates; only use the hard-coded allow-list in `server.py`.
- Prefer small changes; preserve the simple JSON + Flask design unless the user asks for a larger migration.
