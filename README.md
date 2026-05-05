# Print tracking system

End-to-end flow: **Windows spooler → agent → FastAPI backend → PostgreSQL → static dashboard**.

Default printer hints (from your HP report) are baked into `agent/config.json`: name substrings for **HP Smart Tank 660-670** map to IP **192.168.1.131**. After you deploy the API, point `api_base_url` at your public backend URL.

## Repository layout

- `backend/` — FastAPI + SQLAlchemy + PostgreSQL
- `frontend/` — HTML / CSS / vanilla JS dashboard
- `agent/` — Windows `win32print` monitor

## Database (PostgreSQL)

Create a database named **`print_app`**. For local dev, the sample URL uses user **`postgres`** and password **`root`** (change the user if yours differs):

```text
postgresql://postgres:root@localhost:5432/print_app
```

**Neon:** create a project, create database `print_app` (or use Neon’s default DB name and adjust the path in the URL). Use a connection string with SSL, for example:

```text
postgresql://USER:PASSWORD@ep-xxxx.region.aws.neon.tech/print_app?sslmode=require
```

Set this as `DATABASE_URL` in the backend environment (Render/Railway) or in `backend/.env` locally.

## Backend

### Install & run (development)

**One command (API + sample data + static site):** from the **`print-tracking-system`** folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start-demo.ps1
```

Then open **`http://127.0.0.1:5500/`** (dashboard) and **`http://127.0.0.1:8000/docs`** (API). Uses **SQLite** via `env.local.sqlite` → `.env` if you had no `.env` yet (no local PostgreSQL install required).

---

**Easiest on Windows (API only):** from the `backend` folder, double-click **`run-dev.bat`** or run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run-dev.ps1
```

That script creates `.venv`, installs deps with **`.venv\Scripts\python.exe` only** (no `Activate.ps1`, no broken global `pip`), and starts Uvicorn.

---

**Manual Windows steps:** use the `py` launcher and **only** `python -m pip` (avoids broken `pip.exe` shims that still point at an old, deleted Python).

```powershell
cd print-tracking-system\backend
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Copy env template if you do not have `.env` yet:

```powershell
copy .env.example .env
```

Run the API (no need to “activate” the venv if you use the path below):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Optional: activate the venv in PowerShell, then use `python -m …`:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If `Activate.ps1` is missing, the venv was never created—run `py -3 -m venv .venv` again from the `backend` folder.

#### Windows troubleshooting

| Symptom | What to do |
|--------|------------|
| `Activate.ps1` not found | Create the venv: `py -3 -m venv .venv` (from `backend`). If `.venv` is half-broken, delete the `.venv` folder and run that command again. |
| `Fatal error in launcher` / `pip` cannot find `Python39\python.exe` | Your old Python was removed or moved. Do **not** run `pip` from `AppData\...\Scripts`. Use `py -3 -m venv .venv` then `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. |
| `py` is not recognized | Install [Python for Windows](https://www.python.org/downloads/) and tick **“Add python.exe to PATH”** (or use **“py launcher”**). Then reopen the terminal. |
| You still run `Activate.ps1` or bare `pip` | Use **`run-dev.bat`** / **`run-dev.ps1`** instead, or only **`.venv\Scripts\python.exe -m pip`** — never the old `Python39\Scripts\pip.exe`. |
| FastAPI needs a newer Python | Use **Python 3.10+** (3.11 or 3.12 is fine): `py -3.12 -m venv .venv` if you have that version installed. |

Open the app in your browser at **`http://127.0.0.1:8000/`** or **`http://localhost:8000/`**. Do **not** use `http://0.0.0.0:8000/` — that address is invalid in browsers (even if Uvicorn says it is listening on `0.0.0.0`).

API docs: `http://127.0.0.1:8000/docs`

### Endpoints

| Method | Path | Purpose |
|--------|------|--------|
| POST | `/auth/login` | Body: `username`, `password` → JWT (**public**) |
| POST | `/log-print` | Ingest one print log (**public**; Windows agent) |
| GET | `/logs` | List recent logs (**Bearer token required**) |
| GET | `/logs/filter` | Query params: `username`, `date` (one civil day in IST), `device` |
| GET | `/logs/export` | CSV download for Excel; same query params as filter (**Bearer token**) |
| POST | `/admin/user-alias` | Body: `source_username`, `display_name` — renames user for all past & future logs |
| POST | `/admin/user-quota` | Body: `source_username`, `monthly_page_limit` (JSON `null` removes cap) |
| GET | `/admin/quotas` | All quota rules |
| GET | `/admin/monthly-usage` | IST calendar month page totals per `username_source` |
| GET | `/admin/notifications` | Recent activity (print + quota alerts); optional `after_id` for polling |
| GET | `/health` | Health check |

**Validation:** `pages` must be an integer (≥ 0). If `timestamp` is omitted on POST, the database sets it. `print_type` must be one of the four professional labels or it defaults to monochrome simplex.

**CORS:** set `CORS_ORIGINS` to a comma-separated list of frontend origins (e.g. `https://your-site.netlify.app`), or `*` for local-only testing. The API does not rely on cookies, so this works with static hosting after deploy.

### Deploy (Render / Railway)

1. Push this repo to GitHub.
2. Create a **Web Service** with root directory **`print-tracking-system/backend`** (or monorepo equivalent “root” for that subfolder).
3. **Build:** `pip install -r requirements.txt`
4. **Start:** `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`  
   (A `Procfile` is included; Render/Railway usually accept `uvicorn` there after `pip install`.)
5. Set **`DATABASE_URL`** (Neon URL with `sslmode=require` if required).
6. Set **`CORS_ORIGINS`** to your **exact** deployed dashboard origin(s), e.g. `https://your-site.netlify.app` (no trailing slash). Without this, the browser will block `fetch` from the hosted site to your API.
7. Set **`ADMIN_USERNAME`**, **`ADMIN_PASSWORD`**, and a long random **`JWT_SECRET_KEY`** (same values you use to sign in on **`login.html`**).

### After deploy (checklist)

| Piece | What you do |
|--------|-------------|
| **Backend** | `DATABASE_URL` + `CORS_ORIGINS` set on the host; service shows **Running**; `GET /health` returns `{"status":"ok"}`. |
| **Frontend** | Set **`PRINT_TRACKING_API_BASE`** in **`frontend/config.js`** to your **HTTPS** API URL before deploy. After login, the URL is also kept in **localStorage** for that browser. |
| **Agent** | On the Windows PC, set **`api_base_url`** in **`agent/config.json`** to that same HTTPS API URL and run `python agent.py` (or Task Scheduler). |

## Frontend (Netlify / Vercel / static host)

1. Deploy the **`print-tracking-system/frontend`** folder (drag-and-drop or CI).
2. Open **`login.html`** first (or open **`index.html`** — you will be redirected to login). Sign in with the same **`ADMIN_USERNAME`** / **`ADMIN_PASSWORD`** as on the API host.
3. Ensure **`frontend/config.js`** points at your public API (HTTPS). There is no API URL field in the UI.
4. **Download Excel (CSV)** exports all matching rows (respects filters) with columns including **document** for archival.

### Default admin credentials (local template)

| Field | Value |
|--------|--------|
| **Username** | `admin` |
| **Password** | `PrintAdmin2026` |

These come from **`env.local.sqlite`** / **`backend/.env`** (`ADMIN_USERNAME`, `ADMIN_PASSWORD`). **Change them** and set a strong **`JWT_SECRET_KEY`** before production. On Render/Railway, set the same variables in the service environment; the Windows agent only needs **`POST /log-print`** and does **not** use this login.

The dashboard calls authenticated **`GET /logs`**, **`/admin/*`**, and **`GET /logs/export`**. **`POST /log-print`** stays **public** for the agent.

## Windows agent

### Install & run

```powershell
cd print-tracking-system\agent
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Edit **`config.json`**:

- **`api_base_url`** — your backend URL (`https://...` in production).
- **`printer_ip_defaults`** — already includes your HP Smart Tank / `12607E` → `192.168.1.131`.
- **`monitor_only_printers_containing`** — leave empty to monitor all printers, or set e.g. `HP Smart Tank` to limit polling.

Run:

```powershell
.\.venv\Scripts\python.exe agent.py
```

The agent polls the spooler, detects **new** jobs, and POSTs to `/log-print`. Errors are logged; the loop keeps running.

### Run at startup (Task Scheduler)

1. Open **Task Scheduler** → **Create Task**.
2. **General:** Run whether user is logged on or not (optional); configure for your account.
3. **Triggers:** At startup, or At log on.
4. **Actions:** Start a program  
   - Program: `C:\path\to\agent\.venv\Scripts\python.exe`  
   - Arguments: `C:\path\to\agent\agent.py`  
   - Start in: `C:\path\to\agent`
5. Save and test **Run**.

Alternatively use **NSSM** or a Windows **Service** wrapper if you need a true service account.

## Security notes

- Do **not** commit production secrets. This repo’s **`.gitignore`** excludes `backend/.env`; use host env vars on Render/Railway.
- Restrict **`CORS_ORIGINS`** in production.
- Prefer HTTPS for `api_base_url` on the agent once the API is public.

## Quick local stack

1. Start PostgreSQL with database `print_app` and user/password matching `DATABASE_URL`.
2. `python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` from `backend`, then open `http://127.0.0.1:8000/`.
3. Open `frontend/index.html` via a static server (or Live Server) so `fetch` is not blocked; set `config.js` to `http://127.0.0.1:8000`.
4. Run `python agent.py`; print a test page to your HP Smart Tank.
