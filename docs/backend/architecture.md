# Architecture

## Layers

Dependencies point downwards. A lower layer never imports from a higher one.

| Layer | Path | Responsibility | May import |
|---|---|---|---|
| Routers | `app/api/` | HTTP only: paths, parameters, status codes, response models | `services`, `schemas`, `core/deps` |
| Services | `app/services/` | Business logic and queries; raise `ServiceError` | `models`, `schemas`, `domain`, `integrations`, other services |
| Schemas | `app/schemas/` | Pydantic request and response models | `schemas/base` |
| Models | `app/models/` | SQLAlchemy ORM tables | `db` |
| Domain | `app/domain/` | Pure rules with no database or HTTP imports | nothing |
| Integrations | `app/integrations/` | ČSPS and Yarmill HTTP clients and their payloads | `core/config` |
| Jobs | `app/jobs/` | Sync jobs with a CLI entry point and an SSE generator | `services`, `integrations`, `models` |
| Core | `app/core/` | Settings, deps, middleware, error handlers, logging | `auth`, `db`, `services/errors` |

Known leftovers: `services/yarmill_sync.py` keeps its own `YarmillSyncError` instead of `ServiceError`, and `integrations/csps/profile.py` imports `SwimmerData` from `app/jobs/utils.py` (the layer rule above says it should not). `get_season_for_date` lives in `services/attendance_admin.py` and is imported by two other services, which the rules allow.

## Request lifecycle

1. **Middleware** (`core/middleware.py`): CORS. Request logging is added by `core/logging.py`.
2. **Router** (`api/*.py`): matches the path. Rate limits (`api/limiter.py`) apply to some routes.
3. **Dependencies** resolve the inputs:
   - `DbSession` (`core/deps.py`): one SQLAlchemy session per request, closed afterwards by `get_db`.
   - `CurrentUser` and `AdminUser`: the authenticated user from the bearer token (see Auth).
4. **Handler** calls a service function with the session and the validated payload.
5. **Service** runs queries, mutates models, and commits. It raises `ServiceError(detail, status_code)` for expected failures.
6. **Response**: the handler returns a Pydantic model. FastAPI validates it against `response_model` and serialises it.

Errors: `ServiceError` is turned into `{"detail": ...}` JSON with the given status by a single handler (`core/errors.py`, registered in `main.py`). `HTTPException` gives the same shape. A few routers still raise `HTTPException` directly (for example `api/personal_bests.py`); new code should raise `ServiceError`.

## Sessions

- Requests: `get_db` yields a session per request. Routes are plain `def`, so FastAPI runs them in the threadpool and the blocking SQLAlchemy calls do not block the event loop.
- SSE sync endpoints (`/admin/sync/results`, `/admin/sync/competitions`): the generator opens and closes its own session (`SessionLocal`). It must not reuse the request session.
- CLI jobs: each job opens its own `SessionLocal()` and closes it in `finally`.

## Auth

- `app/auth.py`: JWT (HS256, 60 minute expiry, PyJWT) in a bearer token. Passwords are hashed with argon2.
- `SECRET_KEY` is required outside `ENV=development`. In development a fallback key is used.
- `get_current_user` decodes the token, loads the user, and rejects inactive users with 403.
- `get_current_admin` requires `role == UserRole.ADMIN` (403 otherwise).
- Roles are `admin` and `coach` (`models/users.py`). Coaches are scoped to groups through `CoachGroup` rows; admins see everything.
- Coaches register themselves; an admin approves them by setting `is_active` (`/admin/users/{id}/approve`).

## Startup

`app/main.py` fails fast when `TARGET_CLUB` is empty. Settings validation fails when `DATABASE_URL` is missing, or when `SECRET_KEY` is missing outside development. Logging, middleware, error handlers and routers are then registered in that order.
