# Backend docs

Documentation for the Plavdata backend (`backend/`). Written for people and AI agents working on the code. Each page links to the code it describes instead of copying it, so the code stays the source of truth.

## Pages

- [architecture.md](architecture.md): layers, request lifecycle, sessions, errors, auth
- [data-pipeline.md](data-pipeline.md): ČSPS data sync order and job entry points
- [domain-rules.md](domain-rules.md): club records, progression, record chances, discipline codes
- [api-contract.md](api-contract.md): every route, its auth rule and response model
- [models.md](models.md): database tables, relationships and nullability
- [integrations.md](integrations.md): ČSPS and Yarmill clients
- [conventions.md](conventions.md): code style, how to add endpoints, jobs and models

## Stack

- Python 3.14, managed with `uv` (`backend/pyproject.toml`, `backend/uv.lock`)
- FastAPI, Pydantic 2, pydantic-settings
- SQLAlchemy 2.x with `Mapped` models, psycopg 3 (PostgreSQL)
- Alembic for migrations (`backend/alembic/`)
- PyJWT (HS256) and argon2 for auth

## Folder layout

```
backend/app/
  main.py          app assembly: logging, middleware, error handlers, routers
  core/            Settings, DB-session dependencies, middleware, errors, logging, router list
  api/             thin FastAPI routers (HTTP only)
  services/        business logic; raises ServiceError
  schemas/         Pydantic request and response models
  models/          SQLAlchemy ORM models
  domain/          pure rules: discipline codes, record rules
  integrations/    ČSPS and Yarmill HTTP clients and payload models
  jobs/            data-sync jobs; CLI entry points and SSE generators
  auth.py          JWT, password hashing, current-user dependencies
  db.py            engine, SessionLocal, Base
  constants.py     domain constants
backend/alembic/   migrations
backend/app/scripts/create_admin.py   create the first admin user
```

## Configuration

All configuration is read once through `app/core/config.py` (`get_settings()`). `.env` is not loaded by the app itself. Docker Compose passes the variables into the container. For local runs outside Docker, export the variables first.

| Variable | Required | Default | Used for |
|---|---|---|---|
| `DATABASE_URL` | yes | none | SQLAlchemy engine |
| `TARGET_CLUB` | yes | `""` | club abbreviation for ČSPS queries (`PKBoh`) |
| `ENV` | no | `development` | `development` allows any CORS origin and a fallback secret |
| `SECRET_KEY` | yes outside `development` | none | JWT signing |
| `CORS_ORIGINS` | outside `development` | empty | comma-separated allowed origins |
| `ENV_NAME` | no | `local` | label in request logs |
| `LOKI_ENABLED`, `LOKI_URL` | no | off | Loki log handler |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS` | for email | port 1025, from `noreply@plavdata.local` | registration and password emails |
| `ADMIN_NOTIFY_EMAIL` | no | empty | address notified about new coach registrations |
| `YARMILL_API_BASE` | for Yarmill sync | none | Yarmill API base URL |

## Running

Development runs through Docker Compose (`docker-compose.yml`). The backend container runs `alembic upgrade head` and then starts uvicorn. Outside Docker:

```bash
cd backend
set -a && source ../.env && set +a   # export the variables from the root .env
uv run uvicorn app.main:app --reload
```

Jobs are run as modules from `backend/`, for example `uv run python -m app.jobs.sync_results --after 2024-01-01`. See [data-pipeline.md](data-pipeline.md).
