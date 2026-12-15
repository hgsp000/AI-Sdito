# AI Short Drama Studio — Core Backend

FastAPI + SQLAlchemy 2.0 backend for the AI Short Drama Studio platform.
Phase 2 scope: user/role/permission system, project management, episodes,
scripts, characters, scenes, assets, operation logs, and read-only probes for
ComfyUI / Qwen.

## Stack

- **Python** 3.13, **FastAPI**, **Uvicorn**
- **SQLAlchemy** 2.0 (sync) + **Alembic** migrations
- **PostgreSQL** (prod, `psycopg` 3) / **SQLite** (dev & tests)
- **JWT** (PyJWT) auth, **Argon2id** password hashing
- **pydantic-settings** configuration

## Quick start (local, SQLite)

```bash
cd backend
python -m venv ../.venv && source ../.venv/bin/activate
pip install -e ".[dev]"

# zero-config dev run (SQLite, in-memory-ish file, default admin)
export DATABASE_URL="sqlite:///./data/drama.db"
export SEED_ON_START=true
uvicorn app.main:app --reload --port 8090
# docs: http://localhost:8090/docs   health: http://localhost:8090/health
```

Default seeded admin: `admin` / `admin123456` (change before production).

## Configuration

Settings come from environment variables or a `.env` file (see `.env.example`).
Key knobs:

| Variable | Default | Notes |
|---|---|---|
| `ENVIRONMENT` | `development` | `production` enables strict validation + hides `/docs` |
| `DATABASE_URL` | Postgres DSN | `sqlite:///...` for dev |
| `SECRET_KEY` | shipped default | **must** be set in production |
| `SEED_ADMIN_PASSWORD` | `admin123456` | **must** be changed in production |
| `SEED_ON_START` | `false` | seed roles/permissions/admin on boot |
| `CORS_ORIGINS` | localhost + tauri | JSON array |

**Production guard**: `environment=production` refuses to start with the shipped
default `SECRET_KEY` or the default `SEED_ADMIN_PASSWORD`
(`app/core/config.py::validate_settings`).

## Docker

```bash
cd backend
cp .env.example .env        # set SECRET_KEY + SEED_ADMIN_PASSWORD (+ DATABASE_URL)
docker compose up -d --build
docker compose logs -f api
```

- `db` — Postgres 16, volume `drama_pgdata`, host port `5433`
- `api` — runs `alembic upgrade head` then Uvicorn, volume `drama_logs`
- Host services (ComfyUI `:8188`, Qwen `:8082`) reached via `host.docker.internal`

## Database & migrations

```bash
alembic upgrade head          # migrate
alembic revision --autogenerate -m "msg"   # new migration
python -m app.db.seed         # manual seed (uses DATABASE_URL)
```

## Tests

```bash
pytest tests/          # 40 tests, in-memory SQLite, no external services
```

## Acceptance harness (optional)

Two self-contained scripts exercise the full API against a throwaway database:

```bash
python acceptance_harness.py all   # L3/L4 user+project (26 checks)
python acceptance_part2.py         # L4–L9 incl. permissions/security (93 checks)
```

## Project layout

```
backend/
├── app/
│   ├── api/v1/
│   │   ├── endpoints/      # auth, users, roles, projects, system
│   │   └── router.py
│   ├── core/               # config, security, deps, responses, logging, exceptions
│   ├── db/                 # engine/session, base, types, seed
│   ├── models/             # 16 SQLAlchemy models
│   ├── schemas/            # pydantic request/response models
│   └── services/           # auth, user, role, project, drama, system
├── alembic/                # migrations
├── tests/                  # pytest suite
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

## API surface

- `/health` — shallow health check
- `/api/v1/auth/*` — register, login, refresh, logout, me, change-password
- `/api/v1/users/*` — user CRUD, roles, lock/unlock, reset-password
- `/api/v1/roles/*` — role CRUD + permission assignment
- `/api/v1/projects/*` — projects, members, episodes, scripts, characters,
  scenes, assets, stats, archive/restore
- `/api/v1/system/*` — stats, health, config, operation logs

Responses use a uniform envelope: `{ code, message, data, request_id }`.