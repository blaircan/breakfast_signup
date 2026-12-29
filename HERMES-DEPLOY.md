# Hermes deploy instructions — breakfast.blaircan.com

**Audience:** Hermes agent running on the VPS that already serves `https://breakfast.blaircan.com`.  
**Goal:** Deploy this Seminary Breakfast Signup app so parents use the public page and the teacher uses `/admin`.  
**Do not develop on a laptop.** All work happens on this VPS.

---

## Context (read once)

| Item | Value |
|------|--------|
| Domain | `https://breakfast.blaircan.com` |
| Repo | `https://github.com/blaircan/breakfast_signup.git` |
| Stack | Python 3.11+ · Flask · JSON file storage · nginx reverse proxy |
| Public URL | `https://breakfast.blaircan.com/` |
| Admin URL | `https://breakfast.blaircan.com/admin` |
| Data file | `data/signups.json` (created at runtime; never commit) |
| Secrets | `.env` only (never commit; never print passwords in logs/chat) |

**No application code changes are required for this domain.** The frontend calls relative paths (`/api/...`). Same-origin hosting under `breakfast.blaircan.com` is correct.

**Privacy rules (must preserve):**

- Public UI/API: only show whether a Friday is **Available** or **Taken** (no parent names/emails/phones).
- Full signup details: admin session only + `data/signups.json` on disk.

---

## Phase 0 — Discover current setup (do this first)

Before changing anything, inspect and record:

1. How `breakfast.blaircan.com` is served today:
   - nginx (or Caddy) vhost config path and contents for this domain
   - document root / upstream if any
   - TLS cert location (likely Certbot already)
2. Whether a process already binds the intended app port (default `5000`).
3. A safe app directory (prefer something like `/var/www/breakfast_signup` or an existing sites tree). If the domain already points at a folder, note it.
4. Which system user should own the app (`www-data`, `ubuntu`, `deploy`, etc.).
5. Whether `python3`, `python3-venv`, `git`, and `nginx` are available.

**Do not** overwrite an unrelated site’s config until you know this vhost only serves breakfast signup (or you intentionally replace whatever is there now).

If the domain currently serves static files only, replace that with a reverse proxy to Flask (see Phase 4).

---

## Phase 1 — Get the code

```bash
# Adjust APP_DIR if the host already uses a different sites layout
export APP_DIR=/var/www/breakfast_signup
export APP_USER=www-data   # change if your web user differs

sudo mkdir -p "$(dirname "$APP_DIR")"
if [ ! -d "$APP_DIR/.git" ]; then
  sudo git clone https://github.com/blaircan/breakfast_signup.git "$APP_DIR"
else
  cd "$APP_DIR" && sudo git pull --ff-only origin main
fi

sudo chown -R "$APP_USER:$APP_USER" "$APP_DIR"
```

If `git pull` needs auth for a private repo, use the host’s existing deploy key/credential helper. Do not embed PATs in files that get committed.

---

## Phase 2 — Python environment

```bash
cd "$APP_DIR"
sudo -u "$APP_USER" python3 -m venv .venv
sudo -u "$APP_USER" .venv/bin/pip install --upgrade pip
sudo -u "$APP_USER" .venv/bin/pip install -r requirements.txt
```

Confirm:

```bash
"$APP_DIR/.venv/bin/python" -c "import flask; print(flask.__version__)"
```

---

## Phase 3 — Secrets and data directory

### 3a. Create `.env` (required)

```bash
cd "$APP_DIR"
sudo -u "$APP_USER" cp -n .env.example .env
```

Generate a secret key and set a strong admin password. **Choose a strong `ADMIN_PASSWORD`** (not `change-me`). Prefer writing values without echoing them into shell history when possible.

Recommended `.env` contents for this host:

```env
ADMIN_PASSWORD=<strong-unique-password>
SECRET_KEY=<output of: python3 -c "import secrets; print(secrets.token_hex(32))">
HOST=127.0.0.1
PORT=5000
SESSION_COOKIE_SECURE=1
```

Notes:

- `HOST=127.0.0.1` — Flask listens only on localhost; nginx terminates TLS and proxies.
- `SESSION_COOKIE_SECURE=1` — required because the site is HTTPS.
- `PORT=5000` — change only if 5000 is already taken; keep nginx `proxy_pass` in sync.

Lock down permissions:

```bash
sudo chmod 600 "$APP_DIR/.env"
sudo chown "$APP_USER:$APP_USER" "$APP_DIR/.env"
```

### 3b. Writable data dir

```bash
sudo -u "$APP_USER" mkdir -p "$APP_DIR/data"
sudo chmod 700 "$APP_DIR/data"
# signups.json is created automatically on first write
```

**Never** put `data/signups.json` or `.env` in git.

---

## Phase 4 — systemd service (keep the app running)

Create `/etc/systemd/system/breakfast-signup.service`:

```ini
[Unit]
Description=Seminary Breakfast Signup (Flask)
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/var/www/breakfast_signup
EnvironmentFile=/var/www/breakfast_signup/.env
ExecStart=/var/www/breakfast_signup/.venv/bin/gunicorn --workers 1 --worker-class gthread --threads 4 --bind 127.0.0.1:5001 server:app
Restart=always
RestartSec=3

# Hardening (safe defaults)
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

If `APP_DIR` or `APP_USER` differ, edit `User`, `Group`, `WorkingDirectory`, `EnvironmentFile`, and `ExecStart` to match.

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now breakfast-signup
sudo systemctl status breakfast-signup --no-pager
```

Local smoke test (on the VPS):

```bash
curl -sS http://127.0.0.1:5000/api/status | head -c 400
echo
```

Expect JSON with `availableDates` and `takenDates` (no parent PII).

If it fails: `journalctl -u breakfast-signup -n 80 --no-pager`.

---

## Phase 5 — nginx for breakfast.blaircan.com

Update the **existing** server block for `breakfast.blaircan.com` so `/` proxies to Flask. Prefer editing the current vhost rather than inventing a second conflicting one.

Minimal proxy pattern (TLS can stay as Certbot already configured it):

```nginx
server {
    server_name breakfast.blaircan.com;

    # keep existing listen 443 ssl + certificate lines from Certbot

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

If there is still a `root ...` static-only config for this domain, **remove or comment out** static `root`/`index` handling for `/` so the proxy is used (static HTML alone cannot write shared signups).

Then:

```bash
sudo nginx -t && sudo systemctl reload nginx
```

HTTP→HTTPS redirect should remain if Certbot already set it up.

---

## Phase 6 — Verification checklist

Run from the VPS or any machine:

1. **Public status (no PII)**  
   `curl -sS https://breakfast.blaircan.com/api/status`  
   → JSON only: `availableDates`, `takenDates`.

2. **Public page**  
   Open `https://breakfast.blaircan.com/`  
   → Date cards load; Available / Taken only.

3. **Signup smoke test** (optional; use a real open Friday or clear it after):  
   POST `/api/signup` with JSON body, or use the UI once.  
   → Date becomes Taken for everyone.  
   → `data/signups.json` gains a record.

4. **Admin**  
   Open `https://breakfast.blaircan.com/admin`  
   → Login with `ADMIN_PASSWORD`  
   → Spreadsheet shows parent / student / email / phone / notes for taken dates.  
   → **Clear** frees a date if needed.

5. **Confirm privacy**  
   Public HTML and `/api/status` must **not** include emails or parent names.

6. **Persistence**  
   `sudo systemctl restart breakfast-signup`  
   → Signups still present (JSON on disk).

---

## Phase 7 — Updates later

When GitHub `main` changes:

```bash
cd /var/www/breakfast_signup   # or actual APP_DIR
sudo -u www-data git pull --ff-only origin main
sudo -u www-data .venv/bin/pip install -r requirements.txt
sudo systemctl restart breakfast-signup
```

Back up the roster anytime by copying `data/signups.json`.

---

## What you must NOT do

- Do not commit `.env` or `data/signups.json`.
- Do not expose Flask on `0.0.0.0:5000` publicly if nginx is the public entrypoint.
- Do not log or paste `ADMIN_PASSWORD` / `SECRET_KEY` into chat, tickets, or public issues.
- Do not change `AVAILABLE_DATES` unless the teacher requests a calendar update (list is intentional, not auto-generated).
- Do not add public display of who claimed a date.

---

## Troubleshooting

| Symptom | Check |
|---------|--------|
| 502 Bad Gateway | `systemctl status breakfast-signup`; port in `.env` matches `proxy_pass` |
| Page loads but signup fails | Browser network tab; `journalctl -u breakfast-signup` |
| Admin login always fails | `.env` `ADMIN_PASSWORD`; file readable by service user; restart service after edit |
| Admin works on HTTP cookie issues | `SESSION_COOKIE_SECURE=1` only with HTTPS (this domain is HTTPS) |
| Dates empty / load error | `/api/status` via curl; Flask not running |
| Permission denied writing signups | ownership of `data/`; service `User=` matches owner |
| Old static site still showing | nginx still pointing at a `root` folder — switch to `proxy_pass` |

---

## Success criteria

Hermes is done when:

1. `https://breakfast.blaircan.com/` serves this app (not a stale static copy).
2. Signups persist in `data/signups.json` and show as **Taken** for all visitors.
3. `https://breakfast.blaircan.com/admin` shows the full roster after password login.
4. Public responses never include signup PII.
5. Service restarts on reboot (`systemctl is-enabled breakfast-signup` → enabled).

Report back to the operator: app path used, service name, nginx config path touched, and confirmation of the four URLs/checks above — **without** revealing the admin password.
