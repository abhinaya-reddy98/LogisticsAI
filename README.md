# LogisticsAI – Intelligent Shipment Tracking & Disruption Management Agent

A full-stack logistics dashboard that tracks shipments and uses **Google Gemini** to flag likely delays, explain the risk, and recommend corrective actions. If Gemini is unavailable (no key, quota, network, bad output), a transparent **rule-based fallback** produces the analysis instead.

![Dashboard](docs/screenshots/02-dashboard.png)

## 1. Objectives
- Give operators one place to create, track and manage shipments.
- Detect delayed and **at-risk** shipments early.
- Generate actionable AI recommendations, while **never mixing up AI predictions with carrier-confirmed facts**.

**Important design rule:** `status` (Pending / In transit / Out for delivery / Delivered / Delayed) is the *carrier-confirmed* status. Risk level, scores and recommendations are *predictions*. In the UI predictions use dashed badges and a "prediction" label; the AI can never change a shipment's status.
*(This demo has no live carrier integration: statuses are entered by you through the UI/API.)*

## 2. Key features
| # | Feature |
|---|---|
| 1 | Register / login with JWT, bcrypt password hashing, login lockout after 5 failures |
| 2 | Dashboard: total, delivered, in transit, delayed, at-risk + 5 charts |
| 3 | Create / view / update / delete shipments with unique tracking IDs (`LAI-XXXXXXXXX`) |
| 4 | Origin, destination, current location, ETA, status, progress, weight, carrier |
| 5 | Status updates (adds a tracking event) and delivery-progress visualisation (bar + stepper) |
| 6 | Gemini disruption analysis: risk score, predicted delay, risk factors, recommendations |
| 7 | Rule-based fallback when Gemini is unavailable (clearly labelled) |
| 8 | Search, filter (status / risk / carrier), sort, pagination (server-side) |
| 9 | Shipment details page with tracking history and AI insight history |
| 10 | Validation everywhere, error handling, loading/empty/error states, responsive UI |
| 11 | Auto-creates the database and tables, seeds 14 demo shipments |
| 12 | Swagger docs at `/docs`, pytest suite, smoke test, Postman collection |

**Tech stack:** Python 3.10+ · FastAPI · SQLAlchemy 2 · MySQL (PyMySQL) · React 18 + Vite · Recharts · Google Gemini REST API.

## 3. Architecture
```mermaid
flowchart LR
  B[Browser<br/>React + Vite :5173] -- REST/JSON + JWT --> A[FastAPI :8000]
  A -- SQLAlchemy --> D[(MySQL)]
  A -- generateContent --> G[Google Gemini API]
  A -. on error / no key .-> R[Rule-based fallback]
```
```
LogisticsAI/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, CORS, error handlers
│   │   ├── config.py          settings from backend/.env
│   │   ├── database.py        engine, auto-create DB, init
│   │   ├── models.py          User, Shipment, TrackingEvent, AIAnalysis
│   │   ├── schemas.py         request/response validation
│   │   ├── security.py        bcrypt, JWT, login limiter
│   │   ├── seed.py            demo data
│   │   ├── routers/           auth, shipments, dashboard, ai
│   │   └── services/          ai_service.py (Gemini), risk.py (rules)
│   ├── scripts/               init_db.py, smoke_test.py
│   ├── tests/                 pytest suite
│   ├── requirements.txt  └ .env.example
├── frontend/
│   ├── src/ (pages, components, api.js, auth.jsx, styles.css)
│   ├── package.json  └ .env.example
├── database/schema.sql        SQL schema (optional; the app creates it itself)
├── scripts/                   setup/start/stop/restart/test .ps1, e2e_browser_test.py
└── docs/                      screenshots, Postman collection
```

## 4. Prerequisites (Windows)
| Tool | Version | Download |
|---|---|---|
| Python | 3.10+ (tick **Add python.exe to PATH**) | https://www.python.org/downloads/ |
| Node.js | LTS (18+) | https://nodejs.org/ |
| MySQL Community Server | 8.x | https://dev.mysql.com/downloads/installer/ |
| Gemini API key (optional) | – | https://aistudio.google.com/apikey |

Check in PowerShell: `python --version`, `node --version`, `npm.cmd --version`.

## 5. MySQL setup
1. Install MySQL (choose "Server only"/"Developer Default"). During installation you set a **root password**. Remember it.
2. Make sure the **MySQL80** service is running: `Get-Service MySQL*` (start it with `Start-Service MySQL80`).
3. That's all: the app creates the `logisticsai` database and tables itself on first start. (Optional manual route: `mysql -u root -p < database\schema.sql`.)

## 6. Gemini API key
Open https://aistudio.google.com/apikey → sign in → **Create API key** → copy it into `GEMINI_API_KEY` in `backend\.env`. **No key?** The app still works; AI analysis uses the labelled rule-based fallback. If you get "model not found", change `GEMINI_MODEL` (default `gemini-2.5-flash`) to a model listed in AI Studio.

## 7. Configuration
`backend\.env` (created from `backend\.env.example` by the setup script):

| Variable | Meaning |
|---|---|
| `MYSQL_HOST` / `MYSQL_PORT` | where MySQL runs (`localhost` / `3306`) |
| `MYSQL_USER` / `MYSQL_PASSWORD` | your MySQL login (e.g. `root` + the password from install) |
| `MYSQL_DATABASE` | database name, created automatically (`logisticsai`) |
| `SECRET_KEY` | signs login tokens. 32+ random characters (setup generates one) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | login lifetime (120) |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` | Gemini settings |
| `FRONTEND_ORIGIN` | exact URL of the React app, used for CORS (`http://localhost:5173`) |
| `SEED_DEMO_DATA` | `true` = create demo user + shipments in an empty database |

`frontend\.env`: `VITE_API_BASE_URL=http://127.0.0.1:8000/api` (address of the backend; restart the dev server after changing it).
Never commit or share `.env` files; `.gitignore` already excludes them.

## 8. Install and run (PowerShell, from the project folder)
```powershell
# one time: allow scripts for this run only, then install everything
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1

# edit backend\.env : set MYSQL_PASSWORD (and GEMINI_API_KEY if you have one)
notepad backend\.env

powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1     # start
powershell -ExecutionPolicy Bypass -File .\scripts\stop.ps1      # stop
powershell -ExecutionPolicy Bypass -File .\scripts\restart.ps1   # restart
```
Open **http://localhost:5173** and log in with **demo@logisticsai.com / Demo@12345**. API docs: **http://127.0.0.1:8000/docs**. Logs are in `logs\`.

### Manual alternative (two PowerShell windows)
```powershell
# Window 1 – backend
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env          # then edit .env
.\.venv\Scripts\python.exe -m scripts.init_db        # create DB + tables + demo data
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Window 2 – frontend
cd frontend
copy .env.example .env
npm.cmd install
npm.cmd run dev
```
Reset demo data: `cd backend; .\.venv\Scripts\python.exe -m scripts.init_db --reset` (asks you to type YES).

## 9. How the AI works
1. `POST /api/shipments/{id}/analyze` builds a structured prompt: the shipment, its last 12 tracking events and computed metrics (days to ETA, expected vs actual progress), wrapped in `<shipment_data>` tags and labelled as data.
2. Gemini is called (`generateContent`, JSON output mode, temperature 0.2). The key is sent in a header, never in the URL, and never logged or returned.
3. The reply is parsed defensively (code fences stripped, JSON extracted, validated with Pydantic, scores clamped, level/score made consistent).
4. Any failure (no key, bad key, quota, timeout, network, invalid output) → deterministic rule-based analysis, tagged `fallback_rules` with the reason shown in the UI. After a fatal error during a batch scan, remaining shipments skip Gemini.
5. Result is stored in `ai_analyses`; only the shipment's *predicted* `risk_level` is updated. Recording a new status resets the prediction to the rule-based one, because the data changed.

## 10. API overview (full interactive docs at `/docs`)
| Method & path | Purpose |
|---|---|
| `POST /api/auth/register`, `/login`, `/token` | create account / log in (`/token` is the Swagger "Authorize" form) |
| `GET /api/auth/me` | current user |
| `GET /api/dashboard/summary` | counts, charts data, attention list |
| `GET /api/shipments?search=&status=&risk=&carrier=&sort_by=&order=&page=&page_size=` | list |
| `POST /api/shipments` · `GET/PUT/DELETE /api/shipments/{id}` | CRUD (PUT = partial update) |
| `GET /api/shipments/by-tracking/{tracking_id}` | lookup by tracking ID |
| `POST /api/shipments/{id}/status` | record carrier status update (+event) |
| `POST /api/shipments/{id}/analyze` · `GET .../analyses` | AI analysis / history |
| `POST /api/ai/scan?limit=5` · `GET /api/ai/status` | analyze top risks / is Gemini configured |

```powershell
$t = (Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/auth/login -ContentType application/json `
      -Body '{"email":"demo@logisticsai.com","password":"Demo@12345"}').access_token
Invoke-RestMethod http://127.0.0.1:8000/api/shipments?status=delayed -Headers @{Authorization="Bearer $t"}
```

## 11. Database schema
`users` 1─* `shipments` 1─* `tracking_events`, and `shipments` 1─* `ai_analyses` (all foreign keys `ON DELETE CASCADE`). Unique: `users.email`, `shipments.tracking_id`. Full DDL: [`database/schema.sql`](database/schema.sql).

## 12. Testing
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\test.ps1        # 24 backend tests (separate DB logisticsai_test)
cd backend; .\.venv\Scripts\python.exe -m scripts.smoke_test       # live API check (backend must be running)
```
Postman: import `docs\LogisticsAI.postman_collection.json`, run **Login (demo)** first.
Optional browser test that produced the screenshots (needs `pip install playwright` + `python -m playwright install chromium`; run `init_db --reset` first): `python scripts\e2e_browser_test.py`.

### What was actually verified (honest status)
- ✅ 24 backend tests pass (auth, validation, CRUD, search/filter/sort/pagination, per-user isolation, dashboard, AI success/fallback/error paths).
- ✅ 17 real-browser checks pass (login, dashboard, CRUD, filters, details, AI panel, status update, register, route protection, mobile layout).
- ✅ Verified on **MariaDB 10.11** (MySQL-compatible) on Linux, not on MySQL 8 for Windows.
- ⚠️ **Live Gemini was not tested**: the build sandbox could not reach Google. Request shape, parsing, errors and fallback are tested against a mocked HTTP layer, and the real network-failure path was exercised. First real-key run on your laptop is the true test.
- ⚠️ The `.ps1` scripts were **not executed on Windows** (no PowerShell in the build sandbox). If one fails, use the manual commands in section 8.
- Screenshots below are real captures from the running app. The AI screenshot shows the **rule-based fallback** because no Gemini key was available.

## 13. Screenshots
| | |
|---|---|
| **Login** ![](docs/screenshots/01-login.png) | **Register** ![](docs/screenshots/06-register.png) |

**Dashboard** ![](docs/screenshots/02-dashboard.png)
**Shipment list** ![](docs/screenshots/03-shipments.png)
**Shipment details** ![](docs/screenshots/04-shipment-details.png)
**AI disruption analysis & recommendations (rule-based fallback shown; with a key, the badge says "Gemini")** ![](docs/screenshots/05-ai-analysis.png)

## 14. Troubleshooting
| Problem | Fix |
|---|---|
| `running scripts is disabled` | Use `powershell -ExecutionPolicy Bypass -File .\scripts\<name>.ps1` |
| `Cannot connect to MySQL…` | Start the service (`Start-Service MySQL80`); check `MYSQL_HOST/PORT/USER/PASSWORD` |
| `Access denied for user` | Wrong `MYSQL_PASSWORD` in `backend\.env` |
| `SECRET_KEY is missing or too weak` | Put 32+ random characters in `SECRET_KEY` (see `.env.example`) |
| Browser shows "Cannot reach the server" | Backend not running, or `VITE_API_BASE_URL` wrong; restart `npm run dev` after editing |
| Login works but API calls fail with CORS error | `FRONTEND_ORIGIN` must exactly match the address in the browser (`http://localhost:5173`) |
| `Port 8000/5173 already in use` | Run `stop.ps1`, or `Get-NetTCPConnection -LocalPort 8000` to find the process |
| AI says "Gemini rejected the API key" | Re-copy the key into `GEMINI_API_KEY`; restart the backend |
| AI says "model not found" | Change `GEMINI_MODEL` to an available model |
| AI says "rate limit or quota" | Wait, or use a different key; the fallback keeps working |
| `pip install` fails building a package | Use Python 3.10–3.12 (64-bit) |
| Too many failed logins (429) | Wait 15 minutes or restart the backend |
