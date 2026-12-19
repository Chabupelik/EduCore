# EduCore

[English](README.md) | **Русский**

Self-hosted информационная система учёта учебной деятельности учебного заведения. Объединяет ведение организационной структуры, контингента студентов и преподавателей, учебных планов, экзаменационных ведомостей и аналитических отчётов с экспортом в Excel.

Серверная часть написана на FastAPI с асинхронной работой с PostgreSQL и Redis для хранения сессий, ограничения частоты запросов, распределённых блокировок и версионированного кэша; клиентская часть выполнена в виде SPA на Vue 3.

---

## Архитектура

Проект состоит из трёх компонентов: **Web Client** (Vue 3 SPA), **Backend API** (FastAPI на Python 3.12) и пары хранилищ **PostgreSQL 16 + Redis 7**.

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
│  │ Cookie/Bearer-сессии, роли, CSRF Origin/Referer, RateLimiter     │  │
│  ├──────────────────────────────────────────────────────────────────┤  │
│  │ Services & Export (openpyxl .xlsx)                               │  │
│  │ Структура, студенты, учебный план, ведомости, отчёты, аудит      │  │
│  ├──────────────────────────────────┬───────────────────────────────┤  │
│  │ Repositories (SQLAlchemy async)  │ Cache & Locking               │  │
│  │ SELECT ... FOR UPDATE, запросы   │ VersionedCache, мьютексы      │  │
│  └────────────────┬─────────────────┴───────────────┬───────────────┘  │
└───────────────────┼─────────────────────────────────┼──────────────────┘
                    │ asyncpg                         │ redis-py (async)
┌───────────────────▼───────────────┐ ┌───────────────▼──────────────────┐
│           PostgreSQL 16           │ │             Redis 7              │
│ Доменные таблицы, пользователи,   │ │ Сессии, rate-limit, SET NX EX    │
│ аудит, pg_advisory_xact_lock      │ │ мьютексы, кэш catalog / reports  │
└───────────────────────────────────┘ └──────────────────────────────────┘
```

### Основные принципы
* **Разграничение чтения и записи:** справочники и тяжёлые отчёты отдаются через версионированный кэш в Redis; мутации увеличивают счётчик версии пространства имён и не приводят к устаревшим снимкам в кэше.
* **Транзакционная целостность:** критические операции записи синхронизируются одновременно на уровне процесса (`asyncio.Lock`), распределённого мьютекса в Redis и блокировок PostgreSQL (`pg_advisory_xact_lock`, `SELECT ... FOR UPDATE`).

---

## Предметная область и отчёты

* **Учебная структура и контингент:**
  * Иерархия `отделения -> специальности -> группы -> студенты`.
  * Статусы студентов (`active`, `academic_leave`, `expelled`, `graduated`) и уникальный номер зачётной книжки.
  * Ведение списка преподавателей, справочника дисциплин и учебного плана по специальностям (семестр `1–12`, нагрузка в часах, тип контроля: `exam`, `diff_credit`, `credit`).
* **Ведомости и пересдачи:**
  * Индивидуальное выставление оценок (`/api/grades`) и работа с групповой ведомостью (`/api/grades/sheet-context`, `/api/grades/sheet`).
  * Валидация допустимых оценок по типу контроля: `5`, `4`, `3`, `2`, `absent` для экзаменов и дифференцированных зачётов; `passed`, `failed`, `absent` для зачётов.
  * Хранение номера попытки и автоматический выбор актуальной оценки по последней попытке при расчёте успеваемости и долгов.
* **Аналитика и экспорт в `.xlsx`:**
  * Сводка дашборда (`/api/reports/dashboard`).
  * Пять отчётов с просмотром в интерфейсе и выгрузкой в Excel (`openpyxl` через `run_in_threadpool`, маршруты `/api/reports/.../export`): зачётная книжка студента, экзаменационная ведомость, сводная ведомость группы, академические задолженности и сводка по отделениям.

---

## Кэширование и защита от гонок

* **Версионированный кэш (`VersionedCache`):**
  * Кэшируются списки и справочники в пространстве имён `catalog` (TTL `300` с; список групп — `120` с), а также дашборд и сводные аналитические отчёты в пространстве `reports` (TTL `120` с).
  * Ключи строятся с номером эпохи `cache:{namespace}:v{epoch}:{subkey}`, где `epoch` хранится в `cache:ver:{namespace}`. При изменении данных инвалидация выполняется атомарным `INCR` соответствующих пространств имён в транзакции Redis без `KEYS`/`SCAN`.
  * Промахи кэша проходят через `distributed_mutex` (`cachefill:...`, `ttl_seconds=15`, `wait_timeout=4.0`), а перед записью в Redis повторно сверяется `epoch`, чтобы чтение, стартовавшее до мутации, не записало устаревший результат поверх новой версии.
* **Защита конкурентных операций:**
  * `distributed_mutex` сочетает локальный `asyncio.Lock` (в `WeakValueDictionary`) и распределённую блокировку в Redis (`SET NX EX`) с освобождением только владельцем через Lua-скрипт.
  * Для операций с БД поверх мьютекса берутся транзакционный `pg_advisory_xact_lock` и/или `SELECT ... FOR UPDATE`: первичная регистрация администратора (`auth:setup_admin`), управление сессиями пользователя (`auth:user_sessions:{user_id}`), запись оценок и групповых ведомостей (`grade_write:...`, `grade_sheet:...`), а также создание пользователей и проверка на «последнего активного администратора» (`users:admin_guard`).

---

## Безопасность и аутентификация

* **Пароли и сессии:** пароли хэшируются алгоритмом `Argon2id` (`argon2-cffi`) с автоматическим перехэшированием (`needs_rehash`) при входе. Сессии хранятся в Redis (`session:{token}`, `user_sessions:{user_id}`) со сроком жизни `SESSION_TTL_HOURS` (по умолчанию `24` ч) и передаются через `httpOnly; SameSite=Lax` cookie `educore_session` (также поддерживаются заголовки `Authorization: Bearer` и `X-Session-Token`). При смене собственного пароля отзываются все остальные активные сессии пользователя; при изменении роли/пароля администратором, деактивации или удалении пользователя — все его активные сессии.
* **Роли и аудит:**
  * `admin` — управление пользователями (`/api/users`, веб-раздел `/users`), просмотр журнала действий (`/api/audit-logs`, веб-раздел `/audit`) и все операции с данными.
  * `staff` — ведение структуры, студентов, преподавателей, учебных планов, оценок и отчётов.
  * `viewer` — просмотр данных, отчётов и экспорт без права редактирования.
  * Изменяющие операции (включая вход, настройку администратора и смену пароля) фиксируются в таблице аудита.
* **HTTP-ограничения и rate-limit:**
  * Проверка `Origin`/`Referer` для cookie-аутентифицированных изменяющих запросов (`POST`, `PUT`, `PATCH`, `DELETE`) с учётом `CORS_ORIGINS`.
  * Заголовки ответа `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
  * Ограничение частоты запросов в Redis (`RateLimiter`, по IP и пути): на `/api/auth/setup` и `/api/auth/login` — `20` запросов за `60` с (переиспользуемая зависимость `RateLimiter` по умолчанию рассчитана на `60` запросов за `60` с; IP определяется по `CF-Connecting-IP`, `X-Real-IP`, `X-Forwarded-For` или адресу сокета).
  * Swagger/OpenAPI (`/docs`, `/redoc`, `/openapi.json`) по умолчанию отключены (`SHOW_DOCS=False`).

---

## Стек технологий

| Компонент | Технологии |
|---|---|
| **Backend API** | Python 3.12, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings` |
| **ORM и миграции** | SQLAlchemy 2 (async), `asyncpg`, Alembic |
| **Web Frontend** | Vue 3.5, TypeScript, Vite 5, Pinia, Vue Router, Tailwind CSS, Lucide Icons |
| **Базы данных и кэш** | PostgreSQL 16, Redis 7 |
| **Безопасность и экспорт** | `argon2-cffi` (Argon2id), `openpyxl` (`.xlsx`) |
| **Инфраструктура и CI** | Docker, Docker Compose, GitHub Actions (`ruff`, `mypy`, `pytest`, `vue-tsc`) |

---

## Структура репозитория

```text
.
├── app/
│   ├── api/              # Роутеры /api/* (v1), зависимости, RateLimiter
│   ├── core/             # Настройки, Argon2id/токены, VersionedCache и мьютексы
│   ├── db/               # Асинхронная сессия SQLAlchemy и пул Redis
│   ├── models/           # Модели PostgreSQL и перечисления (enums)
│   ├── repositories/     # Репозитории доступа к данным
│   ├── schemas/          # Pydantic-схемы запросов и ответов
│   ├── services/         # Бизнес-логика, отчёты, аудит и экспорт .xlsx
│   └── main.py           # Точка входа FastAPI, middleware, health/ready
├── frontend/             # Веб-клиент на Vue 3 + TypeScript (Vite)
├── migrations/           # Миграции схемы БД (Alembic)
├── tests/                # Модульные и API-тесты (pytest)
├── .github/workflows/    # CI/CD пайплайн (тесты, сборка фронта, деплой)
├── .pre-commit-config.yaml # Pre-commit хуки (ruff, mypy, conventional commits)
├── alembic.ini           # Конфигурация Alembic
├── docker-compose.yml    # db (PostgreSQL) + redis + backend (127.0.0.1:51235 -> 8000)
├── Dockerfile            # Сборка backend-образа на python:3.12-slim
├── LICENSE               # Лицензия MIT
├── mypy.ini              # Конфигурация mypy
├── pyproject.toml        # Конфигурация ruff и mypy
├── README.md             # Документация на английском (основная)
├── README.ru.md          # Документация на русском
├── requirements.txt      # Python-зависимости сервера
├── requirements-dev.txt  # Dev-зависимости (pytest, aiosqlite, ruff, mypy, pre-commit)
└── .env.example          # Шаблон переменных окружения
```

---

## Сборка и запуск

### 1. Серверная часть (Docker Compose)

1. Клонируйте репозиторий и создайте `.env`:
   ```bash
   git clone https://github.com/Chabupelik/EduCore.git
   cd EduCore
   cp .env.example .env
   ```

2. Заполните `.env` (все основные параметры приведены в `.env.example`):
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

   # Необязательно: если не указаны, первый администратор создаётся на странице входа
   INITIAL_ADMIN_USERNAME=
   INITIAL_ADMIN_PASSWORD=
   ```
   При необходимости в `.env` также задаются `CORS_ORIGINS` (список разрешённых origin через запятую), `COOKIE_SECURE` (`True`/`False`, иначе определяется по HTTPS/`X-Forwarded-Proto`) и `SESSION_COOKIE_NAME`.

3. Запустите контейнеры и примените миграции Alembic:
   ```bash
   docker compose up -d --build
   docker compose exec -T backend alembic upgrade head
   ```
   Контейнер `backend` публикует порт `127.0.0.1:51235` (healthcheck-маршруты `/health`, `/api/ping`, `/ready` доступны только из внутренней/loopback-сети). Перед ним рекомендуется поставить reverse proxy (например, Nginx с TLS), который отдаёт статическую сборку `frontend/dist` и проксирует `/api` на `http://127.0.0.1:51235`.

### 2. Веб-клиент (разработка и сборка)

1. Для локальной разработки:
   ```bash
   cd frontend
   npm ci
   npm run dev
   ```
   Dev-сервер Vite запускается на порту `3000` и проксирует `/api` на `http://127.0.0.1:51235`.

2. Для проверки типов (`vue-tsc --noEmit`) и продакшен-сборки в `frontend/dist`:
   ```bash
   cd frontend
   npm run build
   ```

### 3. Проверки и тесты

Тесты используют изолированную БД SQLite (`aiosqlite`) и имитацию Redis из `tests/conftest.py`, поэтому запускаются без поднятых контейнеров PostgreSQL и Redis:

```bash
pip install -r requirements.txt -r requirements-dev.txt
ruff check .
ruff format --check .
mypy app --ignore-missing-imports
python -m pytest -v
```

---

## Лицензия

Проект распространяется под лицензией **[MIT](LICENSE)**.
