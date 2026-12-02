# Backend refactor plan

Goal: modernise the backend (Python 3.14, SQLAlchemy `Mapped`, typed Pydantic, clear module layout) **without changing behaviour**. No new features. Frontend is not touched.

Each chunk is sized for one small-model session. Do **one chunk at a time**, tick its box, stop and report.

---

## Rules for every chunk (read first)

1. **Never run anything** (no `uv`, `ruff`, `alembic`, `npm`, `make`, no git commit/push). Edit files only. Steps marked **USER** are for the human.
2. **Frozen contract**, do not change:
   - route paths, HTTP methods, status codes, Czech and English `detail` messages
   - JSON keys and their casing (some models are camelCase, some snake_case, keep each as is)
   - value formats (a `date: datetime` field stays `datetime`; do not "fix" it)
   - DB tables, columns, nullability, constraints, index names, FK `ondelete`
3. Casing rule for Pydantic: a model that currently has `alias_generator = to_camel` is camelCase and stays so; one without it is snake_case and stays so.
4. Python style: `X | None`, `list[...]`, `dict[...]`; no `typing.List/Dict/Optional/Union/Tuple/Set`; `StrEnum` over `(str, Enum)`; no `from __future__ import annotations` (3.14 does not need it); `ConfigDict` over `class Config`.
5. Comments: do not add comments or docstrings that restate the code. Keep a comment only if it explains a non-obvious *why* (domain rule, upstream API quirk, ordering constraint). When touching a file, delete banner comments (`# -----`), `Args/Returns` docstrings and comments that restate the code.
6. Only touch the files named in the chunk. If an import elsewhere breaks because you moved something, fix that import and list it in your report.
7. After the chunk, report: files changed, anything surprising, anything skipped.

### Mapped-column cheat sheet (used in phase 2)

| Old | New |
|---|---|
| `Column(Integer, primary_key=True, index=True)` | `id: Mapped[int] = mapped_column(primary_key=True, index=True)` (**keep `index=True`**: it creates a separate `ix_*` index, so dropping it changes the schema) |
| `Column(String, nullable=False)` | `x: Mapped[str]` |
| `Column(String)` or `nullable=True` | `x: Mapped[str \| None]` |
| `Column(Boolean, default=False)` (nullable by default!) | `x: Mapped[bool \| None] = mapped_column(default=False)` |
| `Column(Boolean, nullable=False, default=False, server_default=text("false"))` | `x: Mapped[bool] = mapped_column(default=False, server_default=text("false"))` |
| `Column(Integer, ForeignKey("t.id"))` (nullable by default!) | `x: Mapped[int \| None] = mapped_column(ForeignKey("t.id"))` |
| `Column(String(20), ...)` | keep the length: `mapped_column(String(20))` |
| `Column(DateTime(timezone=True), ...)` | keep the type explicit: `mapped_column(DateTime(timezone=True))` |
| `relationship("X", back_populates=...)` | `x: Mapped["X"] = relationship(back_populates=...)`, `Mapped[list["X"]]` for collections, `Mapped["X \| None"]` for nullable |

**Nullability must be identical to today.** `Column(...)` without `nullable=False` is nullable, so it becomes `| None`. Do not tighten anything.

---

## Phase 0: Baseline (USER only)

- [x] **0.1** Start the backend, save `http://localhost:8000/openapi.json` to `docs/backend/baseline/openapi.json`. This is the contract snapshot; it is diffed after every phase.
- [ ] **0.2** Run `alembic revision --autogenerate -m check` once. It must produce an empty `upgrade()`. Delete the file after. If it is not empty, note what differs (existing drift, not caused by us).
- [ ] **0.3** Save one real JSON sample of each CSPS endpoint (results page, competitions year, competition-tags, user-profile) to `docs/backend/baseline/csps/*.json`. Used in chunks 3.9 and 4.x.

---

## Phase 1: Toolchain and Python 3.14

- [x] **1.1 Version bump.** Edit `backend/.python-version` → `3.14`; `backend/pyproject.toml`: `requires-python = ">=3.14"`, ruff `target-version = "py314"`; `backend/Dockerfile` image → `ghcr.io/astral-sh/uv:python3.14-bookworm-slim`. Nothing else.
- [x] **1.2 Dependencies.** In `backend/pyproject.toml`: first grep `backend/` (including `alembic/`) for imports of `sqlmodel`, `yaml`, `openpyxl`, `unidecode`, `lxml`, `bs4`. Remove from `dependencies` only those with zero imports. Remove `black` from dev group. Raise floors: `sqlalchemy>=2.0.44`, `pydantic>=2.12`, keep others. Add `pydantic-settings` and `pyjwt`; remove `python-jose[cryptography]`. Keep `cryptography` only if something still imports it (otherwise remove). Do not edit `uv.lock`.
- [x] **1.3 Ruff config.** In `pyproject.toml` add rule sets `ASYNC`, `FAST`, `PERF`, `T20` to `select`; set `line-length = 100`; remove the stale `tests/**` per-file ignores. Leave other settings.
- [x] **1.4 JWT swap.** In `backend/app/auth.py` replace `jose` with `PyJWT` (`import jwt`; `jwt.encode`/`jwt.decode(..., algorithms=[ALGORITHM])`; catch `jwt.InvalidTokenError`). Same token format, same claims (`sub`, `exp`). Grep for other `jose` users first. Leave the rest of the file alone.
- [x] **1.5 USER:** `uv lock --upgrade`, rebuild the image, check it boots. Then `uv run ruff check --select UP,I --fix . && uv run ruff format .` and commit that mechanical diff alone. Tell the agent what ruff could not fix.
- [x] **1.6 Leftover typing.** Grep `backend/app backend/scripts` for `List[`, `Dict[`, `Optional[`, `Union[`, `Tuple[`, `Set[`, `from typing import`, `(str, Enum)`. Fix every remaining hit by hand per rule 4. Do not touch `class Config` (phase 3).

---

## Phase 2: ORM (`Mapped`)

Files only inside `backend/app/models*`, `backend/app/db.py`, plus import fixes. DB schema must not change.

- [x] **2.1 `db.py`.** Replace `declarative_base()` with `class Base(DeclarativeBase): pass`. Keep names `Base`, `engine`, `SessionLocal`, `get_db`, `DATABASE_URL` and the missing-env error. Add return type `Iterator[Session]` to `get_db`.
- [x] **2.2 Split `models.py` into a package** (mechanical, no conversion yet): `models/__init__.py` (re-exports **every** model, `Base`-registered, so `import app.models` registers all tables for Alembic), `swimming.py` (Course, Discipline, Group, Swimmer, Result, PersonalBest, AgeCategory, ClubRecord, ApiSync), `competitions.py` (CompetitionTag, `competition_tag_association`, Competition), `attendance.py` (Season, SeasonGroupMember, TrainingSchedule, CoachGroup, Training, Attendance), `users.py` (User). Delete `models.py`. Existing `from app.models import X` imports must keep working. Move the monkey-patched `Swimmer.personal_bests` / `Swimmer.results` into the `Swimmer` class body (cascade `all, delete-orphan` unchanged).
- [x] **2.3 Convert `models/users.py` and `models/competitions.py`** to `Mapped`. `CompetitionTag.competitions` backref → explicit `back_populates` on both sides.
- [x] **2.4 Convert `models/attendance.py`.** Keep every `ondelete`, constraint and index name. Keep `Training.saved_at` as `DateTime(timezone=True)`.
- [x] **2.5 Convert `models/swimming.py` part 1:** Course, Discipline, Group, AgeCategory, ApiSync, Swimmer. Keep the `group_display_name` property. Rename nothing.
- [x] **2.6 Convert `models/swimming.py` part 2:** Result, PersonalBest, ClubRecord. Keep both `Index(...)` definitions with the same names. Use `TYPE_CHECKING` imports or string refs for cross-module relationships.
- [x] **2.7 USER:** `alembic revision --autogenerate` must be empty; compare `openapi.json` to the baseline (must be identical); smoke-test the app. **Result:** autogenerate shows pre-existing SQLite-era drift in the live DB (not caused by the refactor), so no migration is applied. OpenAPI differs only by the `input`/`ctx` fields in `ValidationError` from the FastAPI/Pydantic upgrade; the new file is the baseline from now on (old one kept as `openapi.pre-upgrade.json`).

---

## Phase 3: Schemas and API contract

Order matters: 3.1 first.

- [x] **3.1 Base classes.** Create `backend/app/schemas/__init__.py` and `schemas/base.py`: `class ApiModel(BaseModel)` with `ConfigDict(from_attributes=True)` and `class CamelModel(ApiModel)` with `ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)`. Do not move anything yet.
- [x] **3.2 Split `api/schemas.py` part 1:** create `schemas/swimmers.py` (SpecialNameMixin, BaseSwimmerModel, BaseSwimmerOut, GroupedSwimmersOut, SwimmerOut, SwimmerSearchResult, SwimmerBasicInfo), `schemas/common.py` (DisciplineOut, CourseOut). Convert `class Config` → base classes per rule 3. Leave the old `api/schemas.py` re-exporting from the new places so nothing else breaks yet.
- [x] **3.3 Split part 2:** `schemas/personal_bests.py` (PersonalBestOut, PersonalBestStrippedOut, SwimmerPersonalBestOut, `PBGroupOut` and `PB_Payload` from `api/personal_bests.py` → rename payload to `PersonalBestFilter` and use it directly instead of `dict(payload)`; empty/None lists must still mean "no filter"), `schemas/results.py` (BaseResultOut, ResultOut, SwimmerResultOut + inline models from `api/results.py`: ComparisonRequest, ClubRecordOut, RecordProgressionStepOut, RecordHolderOut, SwimmerResultRowOut, PaginatedSwimmerResultRowOut).
- [x] **3.4 Split part 3:** `schemas/relay.py` (RelaySwimmerInfo, RelayResult, BestRelayResponse, TeamResult, EqualRelaysResponse + request models from `api/utils.py`), `schemas/profile.py` (SwimmerStats, TopResult, StartsByYear, CompetitionResultDetailOut, CompetitionDetail, PersonalBestDetail, PersonalBestsByCourse, StartsByStroke, QuarterlyImprovement, RecordChanceOut, SwimmerClubRecord, SwimmerProfileResponse). Delete `api/schemas.py` and fix all imports (`grep -rn "api.schemas"`).
- [x] **3.5 Inline schemas: admin.** Move models from `api/admin.py` to `schemas/admin.py`. Type `BulkUpdateSwimmersResponse.errors` as `list[BulkUpdateError]` (`swimmer_id: int`, `error: str`). `Query(regex=...)` → `pattern=`. Keep field names.
- [x] **3.6 Inline schemas: attendance.** Read `api/attendance.py`, `api/admin_attendance.py` first. Move their Pydantic models to `schemas/attendance.py` and `schemas/attendance_admin.py`. Keep the `get_season_for_date` / `SeasonOut` cross-import working.
- [x] **3.7 Inline schemas: groups, competitions, auth, yarmill.** Same: read each router, move models to `schemas/groups.py`, `schemas/competitions.py`, `schemas/auth.py`, `schemas/yarmill.py`.
- [x] **3.8 Non-mutating name fix.** In `schemas/swimmers.py` rewrite `SpecialNameMixin` so it never calls `setattr` on an ORM object: for non-dict input build a new dict of the needed attributes. Same output for the same input.
- [x] **3.9 Replace factories with from_attributes where equivalent.** `SwimmerOut.with_age`, `PersonalBestOut.with_ages`, `DisciplineOut.rename_freestyle`, the field-by-field builders in `api/results.py` (`get_results`, `get_all_club_records`, `get_all_record_holders`). Use `computed_field` / validators / `model_validate` where the output JSON stays identical (same keys, same order, same values). If not obviously identical, leave the factory and write a note in your report. Depends on 4.2 for the K→VZ helper; until then keep the logic local. **Result:** left the factories as they are (`SwimmerOut.with_age`, `PersonalBestOut.with_ages`, `DisciplineOut.rename_freestyle`, the result builders in `api/results.py`). Each needs computed fields or alias mapping that I could not verify without running the app. Revisit in phase 5.
- [x] **3.10 Typed profile.** `crud/swimmer_profile.py` currently returns hand-written camelCase dicts. Change its functions to return the `schemas/profile.py` models (snake_case fields, camel aliases come from `CamelModel`). `api/swimmers.py` then assembles `SwimmerProfileResponse` from them. JSON output must be identical.
- [x] **3.11 Typed dashboard.** `GET /stats/dashboard` is `response_model=dict`. Read `crud/stats.py` and the frontend consumer (`grep -rn "stats/dashboard" frontend/src`, and the type it uses). Add `schemas/stats.py` models matching exactly the dict keys currently produced (keep casing), return them from `get_dashboard_stats`, set `response_model`.
- [x] **3.12 Type `GET /personal_bests/grouped`** (no `response_model` today) the same way: read what it returns, add the model, no output change.
- [ ] **3.13 USER:** diff `openapi.json` against baseline. Expected differences: only new `response_model` details for 3.11/3.12 and removed `regex` → `pattern`. Anything else is a bug.

---

## Phase 4: Structure and integrations

Target layout:

```
backend/app/
  core/          config.py  db.py(optional move)  security.py  deps.py  logging.py  middleware.py
  models/  schemas/
  domain/        disciplines.py  record_rules.py
  services/      one module per feature (was crud/ + services/)
  integrations/  csps/{client,schemas,urls}.py   yarmill/{client}.py
  jobs/          the old scripts/db/* (CLI + importable)
  api/           thin routers
```

- [x] **4.1 Settings.** Create `core/config.py` with `class Settings(BaseSettings)`: `database_url`, `target_club`, `env` (default `development`), `secret_key`, `cors_origins`, `yarmill_api_base`, SMTP fields (look at `services/email.py` for names), Loki fields (look at `core/logging.py`). Production requires `secret_key` (validator replaces the manual check in `auth.py`). Expose `get_settings()` with `lru_cache`. Do not replace consumers yet. Env var names must stay the same.
- [x] **4.2 Use Settings:** `db.py`, `auth.py`, `core/middleware.py`. Keep error semantics (missing DB url fails at startup; prod without SECRET_KEY fails). **Note:** `ENV` now defaults to `development` everywhere (the old middleware default was `production`). Both compose files set `ENV` explicitly, so this only affects runs outside Docker.
- [x] **4.3 Use Settings:** `constants.py` (`TARGET_CLUB`), `main.py`, `services/email.py`, `services/yarmill.py`, `core/logging.py`. Remove the `os.getenv` calls.
- [x] **4.4 Discipline helper.** Create `domain/disciplines.py` with `to_display_code("100 K") -> "100 VZ"` and `to_db_code("100 VZ") -> "100 K"`, plus a SQL expression helper for the display-code `case(...)` used in `crud/results.py`. Replace the duplicates in `schemas/common.py`, `crud/common.py`, `crud/results.py` (python and SQL), `api/results.py`/`crud/results.py` (`replace(" VZ", " K")`); grep `"VZ"` and `" K"` across `app/` for others, including `crud/stats.py`. Behaviour must be identical, including the `.upper()` in `build_result_entry`.
- [x] **4.5 Record rules.** Move `RECORD_DISCIPLINES` and `EXCLUDED_DISCIPLINE_COURSES` from `crud/update_club_records.py` to `domain/record_rules.py`; update imports in `update_club_records.py` and `crud/stats.py`.
- [x] **4.6 CSPS schemas.** Using the samples from 0.3 and the code in `scripts/db/sync_results.py`, `sync_competitions.py`, `scripts/parse/utils.py`, create `integrations/csps/schemas.py`: `CspsResult`, `CspsResultsPage` (`publicStatisticDtos`, `numberOfResults`), `CspsCompetition`, `CspsCompetitionTag`, `CspsUserProfile`, `CspsMembership`. `alias_generator=to_camel`, `extra="ignore"`. Optional only where the samples or the code's `.get(..., default)` show it. Not wired in yet.
- [x] **4.7 CSPS client + URLs.** Create `integrations/csps/urls.py` (move `app/links.py`; build URLs with `urllib.parse.urlencode` instead of 6-positional `.format`; `clubAbbrevs` comes from `settings.target_club`, not literal `PKBoh`) and `integrations/csps/client.py` (`fetch_results_page`, `fetch_competitions`, `fetch_competition_tags`, `fetch_user_profile`, using `HEADERS` from `scripts/config.py`, returning the 4.6 models). Delete `links.py` only when no import is left.
- [x] **4.8 Move jobs.** Move `scripts/db/*.py`, `scripts/config.py`, `scripts/utils.py` to `app/jobs/` (and `scripts/parse` into `integrations/csps/`). `python -m app.jobs.<name>` must keep working (`if __name__ == "__main__"` blocks stay). Fix imports in `api/admin.py` and anywhere else. Update `alembic`/Dockerfile paths only if they reference `scripts`. One job per sub-step is fine: `4.8a` sync_competition_tags + init_db, `4.8b` link_results + calculate_improvements, `4.8c` sync_competitions, `4.8d` sync_results.
- [x] **4.9 One results sync.** In `jobs/sync_results.py` make CLI and SSE generator share a single fetch+save implementation using `integrations/csps/client`. Bulk-load swimmers into a `dict[csps_id, Swimmer]` once and existing results into a set per page instead of one query per row. The SSE generator keeps the same event dicts (`status`, `synced_count`, `message`, Czech texts). Remove the dead `swimmer.id if swimmer else -1`. Unknown discipline/course → skip the row and log (today it crashes).
- [x] **4.10 One competitions sync.** Same for `jobs/sync_competitions.py` using `CspsCompetition`. Keep the month filter semantics (`endDate >= first day of month`).
- [x] **4.11 Yarmill client.** Move `services/yarmill.py` → `integrations/yarmill/client.py` (keep `YarmillError`, `TOKEN_EXPIRED_MESSAGE`), move the Yarmill enums from `constants.py` to `integrations/yarmill/constants.py`. Payload keys stay exactly as is (mixed casing is upstream).
- [x] **4.12 `crud/` → `services/`.** `git mv`-style renames, one sub-step each, fix imports: `4.12a` swimmer_profile + common, `4.12b` stats + results + competition, `4.12c` update_personal_bests + update_club_records (+ their `python -m` entry), `4.12d` tools/best_relay → `services/relay.py`. Delete `crud/` at the end.
- [x] **4.13 Slim `api/yarmill.py`.** Move the private helpers and sync functions (`_effective_duration_minutes`, `_regular_plan_cells`, `_morning_plan_cells`, `_sync_regular_plan`, ...) to `services/yarmill_sync.py`. Routers keep only HTTP concerns (request parsing, `HTTPException` translation). Read the whole file first.
- [x] **4.14 Slim `api/attendance.py`** the same way → `services/attendance.py`. Read first; keep `get_season_for_date` importable from where it lives now or update both importers.
- [x] **4.15 Slim `api/admin_attendance.py`** → `services/attendance_admin.py` (seasons copy-from-previous, config, users).
- [x] **4.16 Slim `api/groups.py`** → `services/groups.py`.
- [x] **4.17 USER:** compare `openapi.json`, run all pipeline jobs once against a dev DB, run SSE syncs from the Control Center.

---

## Phase 5: Endpoint cleanup

- [x] **5.1 Dependency aliases.** Create `core/deps.py`: `DbSession = Annotated[Session, Depends(get_db)]`, `CurrentUser = Annotated[User, Depends(get_current_user)]`, `AdminUser = Annotated[User, Depends(get_current_admin)]`. Don't apply yet.
- [x] **5.2 Apply 5.1 + `async def` → `def`**, one router per sub-step: `5.2a` utils + dashboard_stats, `5.2b` results, `5.2c` personal_bests + competitions, `5.2d` swimmers + groups, `5.2e` auth, `5.2f` admin, `5.2g` attendance + admin_attendance. Rules: convert to plain `def` unless the body `await`s something real. The SSE endpoints in `admin.py` stay `async` (their generators stay async). `reset_password` becomes plain `def` calling `send_email` directly (no `run_in_threadpool`); keep the try/except and the warnings. `api_link_results` etc. that wrap `asyncio.to_thread` become plain `def` calling the function directly. Remove the `= None` default on `current_user` in `get_all_swimmers_admin` (keep it requiring a logged-in user).
- [x] **5.3 SSE sessions.** In `admin.py` `sync_results_action` the request session is shared with worker threads. Make the generator open its own `SessionLocal()` per use and close it. Same event output.
- [ ] **5.4 `db.query` → `select`**, one module per step, same SQL semantics, `db.scalars(...)`/`db.execute(...)`: `5.4a` `services/swimmer_profile`, `5.4b` `services/stats`, `5.4c` `services/results` + `common` + `competition`, `5.4d` `services/relay`, `5.4e` `update_*` services, `5.4f` `api/results` + `api/personal_bests` + `api/swimmers`, `5.4g` `api/admin` + `api/auth` + `auth.py`, `5.4h` attendance services, `5.4i` yarmill services, `5.4j` groups + competitions, `5.4k` `jobs/*`. For `Session.get(Model, id)` use it instead of `filter(id==).first()`. Keep `joinedload`/`contains_eager` options.
- [x] **5.5 Roles as enum.** `class UserRole(StrEnum): ADMIN="admin"; COACH="coach"` in `models/users.py`; replace literal `"admin"`/`"coach"` comparisons. Column stays `String` in DB (values unchanged).
- [x] **5.6 Logging.** Replace every `print(` in `app/` with `logger = logging.getLogger(__name__)` calls (`info` for progress, `warning`/`exception` for errors). Keep messages. CLI entry points of jobs call a small `configure_cli_logging()` so output still shows in the terminal.
- [x] **5.7 Targeted fixes.**
  - `jobs/calculate_improvements.py`: re-raise after rollback (the API currently reports success on failure); move the first-swim sentinel to a named constant with a *why* comment.
  - `GET /swimmers`: remove `joinedload(Swimmer.personal_bests)` (response only needs id/name/surname).
  - `fetch_results` failure path: log and raise instead of returning `[]` silently.
- [x] **5.8 Comment pass.** Per file group (`api/`, `services/`, `jobs/`, `models/`+`schemas/`+`core/`): remove banner comments and restating docstrings per rule 5; keep domain-rule docstrings (club records, progression, record chances, morning groups, Yarmill quirks).
- [ ] **5.9 USER:** diff `openapi.json`, `alembic` empty autogenerate, full manual click-through.

---

## Phase 6: Docs (`docs/backend/`)

Audience: AI agents and new contributors. Short, factual, link to code paths instead of copying code. One file per chunk.

- [ ] **6.1 `docs/backend/README.md`**: index, tech stack, how the pieces fit, folder layout (the Phase 4 tree with one line per folder), how to run (dev compose, env vars from `Settings`).
- [ ] **6.2 `architecture.md`**: layering rules (api → services → models; integrations and jobs never import from api; domain has no DB imports), request lifecycle, session handling, auth.
- [ ] **6.3 `data-pipeline.md`**: the 5-step ČSPS pipeline order, job entry points (`python -m app.jobs.*`), SSE generators, watermarks.
- [ ] **6.4 `domain-rules.md`**: club record semantics, tie-break, progression, record chances, DNF threshold, excluded locations, discipline codes K↔VZ.
- [ ] **6.5 `api-contract.md`**: table of every route with auth level, request/response model, and **casing (camel/snake)**. Include the warning that the frontend depends on these.
- [ ] **6.6 `models.md`**: tables, relationships, nullability notes, known loose spots (nullable FKs/flags kept as is).
- [ ] **6.7 `integrations.md`**: CSPS endpoints and payload models, Yarmill client (link to `Yarmill.md` or fold it in).
- [ ] **6.8 `conventions.md`**: code style rules 4–5 above, `Mapped` cheat sheet, how to add an endpoint, a job, a model + migration.
- [ ] **6.9 Update root `CLAUDE.md`** to the new layout, commands (`python -m app.jobs.*`), point to `docs/backend/`, drop the Makefile section, mention Yarmill. Update `README.md` backend section.

---

## Later (not in this PR)

- Adopt `ty` in CI.
- Tighten nullable columns (FKs on `results`, flags, `swimmers.sex`) with a real migration.
- `date`-typed date fields and unified camelCase wire format (needs a coordinated frontend change).
- Full async stack (`AsyncSession` + `psycopg` 3 + `httpx`) only if load ever justifies it.
