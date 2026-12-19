# EduCore

**English** | [Русский](README.ru.md)

A self-hosted academic records information system for educational institutions. It combines organizational hierarchy tracking, student and instructor rosters, curricula, examination grade sheets, and analytical reports with Excel export.

The backend is built with FastAPI using asynchronous PostgreSQL and Redis for sessions, rate limiting, distributed locks, and versioned caching; the frontend is a Vue 3 SPA.

---

## Architecture

The project consists of three components: **Web Client** (Vue 3 SPA), **Backend API** (FastAPI on Python 3.12), and the **PostgreSQL 16 + Redis 7** storage pair.

```text
┌────────────────────────────────────────────────────────────────────────┐
│                            Web Client (SPA)                            │
│      Vue 3.5 + TypeScript  │  Pinia + Vue Router  │  Tailwind CSS      │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP / REST (/api/*)
┌───────────────────────────────────▼────────────────────────────────────┐
│                   Backend API (FastAPI, Python 3.12)                   │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ API & Guardrails (/api/auth, /api/*)                             │  │
│  │ Cookie/Bearer sessions, roles, CSRF Origin/Referer, RateLimiter  │  │
│  ├──────────────────────────────────────────────────────────────────┤  │
│  │ Services & Export (openpyxl .xlsx)                               │  │
│  │ Structure, students, curriculum, grade sheets, reports, audit    │  │
│  ├──────────────────────────────────┬───────────────────────────────┤  │
│  │ Repositories (SQLAlchemy async)  │ Cache & Locking               │  │
│  │ SELECT ... FOR UPDATE, queries   │ VersionedCache, mutexes       │  │
│  └────────────────┬─────────────────┴───────────────┬───────────────┘  │
└───────────────────┼─────────────────────────────────┼──────────────────┘
                    │ asyncpg                         │ redis-py (async)
┌───────────────────▼───────────────┐ ┌───────────────▼──────────────────┐
│           PostgreSQL 16           │ │             Redis 7              │
│ Domain tables, users, audit log,  │ │ Sessions, rate-limit, SET NX EX  │
│ pg_advisory_xact_lock             │ │ mutexes, catalog / reports cache │
└───────────────────────────────────┘ └──────────────────────────────────┘
```

### Core Principles
* **Read/Write Separation:** Lookup catalogs and heavy reports are served from a versioned Redis cache; mutations increment the namespace epoch counter so stale snapshots are never served.
* **Transactional Integrity:** Critical write paths are synchronized across process (`asyncio.Lock`), distributed Redis mutexes, and PostgreSQL locks (`pg_advisory_xact_lock`, `SELECT ... FOR UPDATE`).

---

## Domain Model and Reports

* **Academic Structure & Roster:**
  * Hierarchy: `departments -> specialties -> groups -> students`.
  * Student statuses (`active`, `academic_leave`, `expelled`, `graduated`) and unique gradebook number.
  * Management of instructors, subject directories, and specialty curricula (semesters `1–12`, workload hours, assessment type: `exam`, `diff_credit`, `credit`).
* **Grade Sheets & Retakes:**
  * Individual grade entry (`/api/grades`) and group grade sheet workflows (`/api/grades/sheet-context`, `/api/grades/sheet`).
  * Validation of allowed grades per assessment type: `5`, `4`, `3`, `2`, `absent` for exams and differentiated credits; `passed`, `failed`, `absent` for pass/fail credits.
  * Tracks attempt numbers and automatically selects the latest attempt when calculating academic performance and outstanding debts.
* **Analytics & `.xlsx` Export:**
  * Dashboard summary (`/api/reports/dashboard`).
  * Five reports viewable in the UI and exportable to Excel (`openpyxl` executed via `run_in_threadpool`, `/api/reports/.../export`): student transcript, exam sheet, group summary sheet, academic debts, and department summary.

---

## Caching and Race-Condition Protection

* **Versioned Cache (`VersionedCache`):**
  * Caches lists and lookup directories in the `catalog` namespace (`300s` TTL; group list — `120s`) and the dashboard plus summary/analytical reports in the `reports` namespace (`120s` TTL).
  * Keys include an epoch number `cache:{namespace}:v{epoch}:{subkey}`, with `epoch` stored in `cache:ver:{namespace}`. On data changes, invalidation executes an atomic `INCR` of the affected namespaces inside a Redis transaction without `KEYS`/`SCAN`.
  * Cache misses pass through `distributed_mutex` (`cachefill:...`, `ttl_seconds=15`, `wait_timeout=4.0`), and the `epoch` is re-checked before writing to Redis so a read that started prior to a mutation cannot overwrite newer data.
* **Concurrency Protection:**
  * `distributed_mutex` combines an in-process `asyncio.Lock` (via `WeakValueDictionary`) with a distributed Redis lock (`SET NX EX`) released strictly by the owner via a Lua script.
  * Database operations under the mutex acquire transactional `pg_advisory_xact_lock` and/or `SELECT ... FOR UPDATE`: initial admin setup (`auth:setup_admin`), user session management (`auth:user_sessions:{user_id}`), individual/group grade writes (`grade_write:...`, `grade_sheet:...`), as well as user creation and last-active-admin protection (`users:admin_guard`).

---

## Security and Authentication

* **Passwords & Sessions:** Passwords are hashed with `Argon2id` (`argon2-cffi`) with automatic rehashing (`needs_rehash`) on login. Sessions live in Redis (`session:{token}`, `user_sessions:{user_id}`) with `SESSION_TTL_HOURS` (default `24h`) and are delivered via an `httpOnly; SameSite=Lax` cookie `educore_session` (`Authorization: Bearer` and `X-Session-Token` headers are also supported). Changing your own password revokes all other active sessions, while admin role/password updates, deactivation, or user deletion revoke all active sessions.
* **Roles & Audit Log:**
  * `admin` — user management (`/api/users`, web route `/users`), audit log viewing (`/api/audit-logs`, web route `/audit`), and all data operations.
  * `staff` — managing structure, students, instructors, curricula, grades, and reports.
  * `viewer` — read-only viewing and export of data and reports.
  * Mutating operations (including login, initial admin setup, and password changes) are recorded in the audit log table.
* **HTTP Guardrails & Rate Limiting:**
  * `Origin`/`Referer` verification for cookie-authenticated mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`) respecting `CORS_ORIGINS`.
  * Security response headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
  * Redis rate limiting (`RateLimiter`, keyed by IP and path): `/api/auth/setup` and `/api/auth/login` — `20` requests per `60s` (reusable `RateLimiter` dependency defaults to `60` requests per `60s`; client IP resolved via `CF-Connecting-IP`, `X-Real-IP`, `X-Forwarded-For`, or socket address).
  * Swagger/OpenAPI (`/docs`, `/redoc`, `/openapi.json`) disabled by default (`SHOW_DOCS=False`).

---

## Technology Stack

| Component | Technologies |
|---|---|
| **Backend API** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings` |
| **ORM & Migrations** | SQLAlchemy 2 (async), `asyncpg`, Alembic |
| **Web Frontend** | Vue 3.5, TypeScript, Vite 5, Pinia, Vue Router, Tailwind CSS, Lucide Icons |
| **Database & Cache** | PostgreSQL 16, Redis 7 |
| **Security & Export** | `argon2-cffi` (Argon2id), `openpyxl` (`.xlsx`) |
| **Infrastructure & CI** | Docker, Docker Compose, GitHub Actions (`ruff`, `mypy`, `pytest`, `vue-tsc`) |

---

## Repository Structure

```text
.
├── app/
│   ├── api/              # /api/* (v1) routers, dependencies, RateLimiter
│   ├── core/             # Config, Argon2id/tokens, VersionedCache, mutexes
│   ├── db/               # Async SQLAlchemy session and Redis pool
│   ├── models/           # PostgreSQL models and enums
│   ├── repositories/     # Data access repositories
│   ├── schemas/          # Pydantic request/response schemas
│   ├── services/         # Business logic, reports, audit, and .xlsx export
│   └── main.py           # FastAPI entrypoint, middleware, health/ready
├── frontend/             # Vue 3 + TypeScript web client (Vite)
├── migrations/           # DB schema migrations (Alembic)
├── tests/                # Unit and API tests (pytest)
├── .github/workflows/    # CI/CD pipeline (tests, frontend build, deploy)
├── .pre-commit-config.yaml # Pre-commit hooks (ruff, mypy, conventional commits)
├── alembic.ini           # Alembic configuration
├── docker-compose.yml    # db (PostgreSQL) + redis + backend (127.0.0.1:51235 -> 8000)
├── Dockerfile            # Backend image based on python:3.12-slim
├── LICENSE               # MIT license
├── mypy.ini              # Mypy type-checker configuration
├── pyproject.toml        # Ruff and Mypy configuration
├── README.md             # English documentation (primary)
├── README.ru.md          # Russian documentation
├── requirements.txt      # Backend Python dependencies
├── requirements-dev.txt  # Dev dependencies (pytest, aiosqlite, ruff, mypy, pre-commit)
└── .env.example          # Environment variables template
```

---

## Build & Run

### 1. Server Setup (Docker Compose)

1. Clone the repository and create `.env`:
   ```bash
   git clone https://github.com/Chabupelik/EduCore.git
   cd EduCore
   cp .env.example .env
   ```

2. Fill in `.env` (all core settings are listed in `.env.example`):
   ```env
   POSTGRES_USER=educore
   POSTGRES_PASSWORD=strong_password_here
   POSTGRES_DB=educore_db
   POSTGRES_HOST=db
   POSTGRES_PORT=5432

   REDIS_HOST=redis
   REDIS_PORT=6379
   REDIS_DB=0

   APP_NAME=EduCore
   SHOW_DOCS=False
   SECRET_KEY=put_random_64char_hex_here
   SESSION_TTL_HOURS=24

   # Optional: if omitted, the first admin is created via the login page
   INITIAL_ADMIN_USERNAME=
   INITIAL_ADMIN_PASSWORD=
   ```
   You can also configure `CORS_ORIGINS` (comma-separated allowed origins), `COOKIE_SECURE` (`True`/`False`, otherwise inferred from HTTPS/`X-Forwarded-Proto`), and `SESSION_COOKIE_NAME` in `.env`.

3. Start the containers and apply Alembic migrations:
   ```bash
   docker compose up -d --build
   docker compose exec -T backend alembic upgrade head
   ```
   The `backend` container exposes `127.0.0.1:51235` (healthcheck routes `/health`, `/api/ping`, and `/ready` are accessible only from internal/loopback networks). In production, place a reverse proxy (e.g., Nginx with TLS) in front to serve `frontend/dist` and proxy `/api` to `http://127.0.0.1:51235`.

### 2. Web Client (Development & Build)

1. Local development:
   ```bash
   cd frontend
   npm ci
   npm run dev
   ```
   The Vite dev server runs on port `3000` and proxies `/api` to `http://127.0.0.1:51235`.

2. Type checking (`vue-tsc --noEmit`) and production build into `frontend/dist`:
   ```bash
   cd frontend
   npm run build
   ```

### 3. Checks and Tests

Tests use an isolated SQLite database (`aiosqlite`) and an in-memory Redis mock from `tests/conftest.py`, so they run without PostgreSQL or Redis containers:

```bash
pip install -r requirements.txt -r requirements-dev.txt
ruff check .
ruff format --check .
mypy app --ignore-missing-imports
python -m pytest -v
```

---

## License

This project is licensed under the **[MIT](LICENSE)** License.
