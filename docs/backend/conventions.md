# Conventions

## Python style

- Python 3.14. Use `X | None`, `list[...]`, `dict[...]`. Do not use `typing.List`, `Optional`, `Union`.
- Enums: `StrEnum` (for example `UserRole`).
- No `from __future__ import annotations`. Python 3.14 evaluates annotations lazily.
- Formatting and lint: `ruff format` and `ruff check` with the config in `backend/pyproject.toml` (line length 100). Type checking will move to `ty` later.
- Comments: keep them for non-obvious *why*: domain rules, upstream API quirks, ordering constraints. Do not add banners, and do not restate the code. Do not write `Args:`/`Returns:` sections.
- Route docstrings stay. FastAPI uses them as the OpenAPI description, so changing them changes the API documentation.
- Logging: `logger = logging.getLogger(__name__)`, never `print()`. CLI entry points call `configure_cli_logging()` from `app/core/logging.py`.

## Where code goes

| You are adding | Put it in |
|---|---|
| An HTTP endpoint | a route in `app/api/<domain>.py` (thin), its models in `app/schemas/<domain>.py`, the logic in `app/services/<domain>.py` |
| Business logic that does not touch HTTP | `app/services/` |
| A pure rule (no DB, no HTTP) | `app/domain/` |
| A call to ČSPS or Yarmill | `app/integrations/<system>/` (client and payload models) |
| A sync job | `app/jobs/<name>.py`: a function, a CLI `__main__` block, and an SSE generator if the admin UI needs progress |
| A setting | a field on `Settings` in `app/core/config.py`, read with `get_settings()` |
| A table | a model in `app/models/<area>.py`, re-exported from `app/models/__init__.py`, plus a migration |

## Routers

- A router function does three things: read the parameters, call a service, return its result. It does not run queries.
- Use the shared aliases from `app/core/deps.py`: `db: DbSession`, `_current_user: CurrentUser`, `_current_user: AdminUser`.
- Use plain `def` unless the function awaits something. Blocking SQLAlchemy calls must not run on the event loop.
- Put `db` first in a signature when the other parameters have defaults. Python requires non-default parameters before defaulted ones.
- Set `response_model` on every new route.

## Services and errors

- Services raise `ServiceError(detail, status_code)` (`app/services/errors.py`). The app-wide handler turns it into `{"detail": ...}`.
- Services do not import `fastapi`. Do not raise `HTTPException` from a service.
- Keep the Czech user-facing messages as they are. Error text is part of the frontend contract.

## Database access

Use SQLAlchemy 2.x `select()`:

```python
group = db.scalars(select(Group).where(Group.id == group_id)).first()    # one model or None
groups = db.scalars(select(Group).order_by(Group.name)).all()             # list of models
rows = db.execute(select(Result.id, Result.time).where(...)).all()        # several columns
group = db.get(Group, group_id)                                           # by primary key
total = db.scalar(select(func.count()).select_from(select(Swimmer).where(...).subquery()))
db.execute(delete(Attendance).where(...).execution_options(synchronize_session=False))
```

- Use `.where()`. `.filter()` also works on a `Select`, but `.where()` is the form the codebase uses.
- `joinedload` on a **collection** needs `.unique()` on the result. Joins to many-to-one relations do not.
- Each job and each SSE generator opens its own `SessionLocal()` and closes it in `finally`.

## Schemas (Pydantic)

- Pick the base class by the wire casing the frontend expects (see [api-contract.md](api-contract.md)):
  - `ApiModel` for snake_case.
  - `CamelModel` for camelCase (adds `alias_generator=to_camel`).
- Do not write `class Config:`. Use the base classes in `app/schemas/base.py`.
- Request models use the same bases as response models, unless the frontend sends a different casing.

## Models

- Use `Mapped[...]` and `mapped_column(...)`. Keep an explicit type when the default mapping would differ (`String(20)`, `DateTime(timezone=True)`, `Text`, `BigInteger`).
- Nullability follows the annotation: `Mapped[int]` is `NOT NULL`, `Mapped[int | None]` is nullable. Match the existing schema when changing a model.
- Keep `index=True` on primary keys. SQLAlchemy creates a separate index for it, so removing it changes the schema.

## Migrations

1. Change the model.
2. `uv run alembic revision --autogenerate -m "short description"` from `backend/`.
3. Read the generated file. Remove any drift that is not part of your change (see the note at the end of [models.md](models.md)), and check that `upgrade()` and `downgrade()` are correct.
4. The backend container runs `alembic upgrade head` at startup (`backend/entrypoint.sh`).

## Checking changes

There is no test suite. Check a change by:

- importing the app (`python -c "import app.main"` with the environment loaded),
- comparing `/openapi.json` with the baseline (the diff should show only the intended changes),
- exercising the affected pages in the frontend.
