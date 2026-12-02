# Models

The ORM models live in `app/models/` (`swimming.py`, `competitions.py`, `attendance.py`, `users.py`). `app/models/__init__.py` re-exports every model, so `from app.models import X` works and Alembic sees all tables. All models use `Mapped[...]` and `mapped_column` (SQLAlchemy 2.x).

The database schema is what Alembic manages. The models describe it; a model change needs a migration (see [conventions.md](conventions.md)).

## Swimming and results

| Table | Model | Purpose | Notes |
|---|---|---|---|
| `courses` | `Course` | `SCM` (25 m) and `LCM` (50 m) | `length` in metres |
| `disciplines` | `Discipline` | e.g. `100 K`, `50 Z` | `code` is the DB code (`K` freestyle) |
| `groups` | `Group` | Training groups; `display_order` controls tabs | `yarmill_group_id`, `is_morning_group` for Yarmill sync |
| `swimmers` | `Swimmer` | Swimmers; unique `csps_id` | `group_id` nullable; `show_in_*` flags default false |
| `results` | `Result` | One swim | `time` in ms; `age_at_result`; `competition_id` nullable |
| `personal_bests` | `PersonalBest` | Best time per swimmer, discipline, course | updated in place by `update_personal_bests` |
| `age_categories` | `AgeCategory` | `9`, `10`, … `14`, `junior`, `open` | `max_age` is the rule |
| `club_records` | `ClubRecord` | A result standing as the record in a category | unique per result and category |
| `api_syncs` | `ApiSync` | Sync watermarks | created by `init_db`, not used by any job |
| `competitions` | `Competition` | Competitions from ČSPS | `csps_competition_id` unique |
| `competition_tags` | `CompetitionTag` | Tags such as "Český pohár" | `csps_competition_tag_id` unique |
| `competition_tag_association` | (Core table) | Competitions ↔ tags | composite primary key |

Relationships:

- `Group.swimmers` ↔ `Swimmer.group_rel`
- `Swimmer.results` ↔ `Result.swimmer`; `Swimmer.personal_bests` ↔ `PersonalBest.swimmer`
- `Result.discipline`, `Result.course`, `Result.competition`, `Result.club_record` (one-to-many)
- `ClubRecord.result` and `ClubRecord.age_category`
- `Competition.tags` ↔ `CompetitionTag.competitions`

Cascades: deleting a swimmer deletes its results and personal bests. Deleting a result deletes its club-record rows.

## Attendance and configuration

| Table | Model | Purpose | Constraints |
|---|---|---|---|
| `seasons` | `Season` | Named, non-overlapping date ranges | unique `name` |
| `season_group_members` | `SeasonGroupMember` | Swimmers in a group for a season | unique (season, group, swimmer); cascades from season and group |
| `training_schedules` | `TrainingSchedule` | Weekly slots (`weekday` 1–7, `HH:MM`) | unique (season, group, weekday) |
| `coach_groups` | `CoachGroup` | Coaches assigned to a group for a season | unique (season, group, user) |
| `trainings` | `Training` | A training held for a group on a date | unique (group, date); `saved_by`, `saved_at` |
| `attendances` | `Attendance` | Present or absent per swimmer per training | unique (training, swimmer); cascades from training |

## Users

| Table | Model | Purpose | Notes |
|---|---|---|---|
| `users` | `User` | Admins and coaches | `role` is `admin` or `coach` (`UserRole`); `is_active` false until approved |

## Nullability: known loose spots

Several columns are nullable on purpose or because they were created that way. They are kept as they are, so the schema does not change in this refactor. Tightening them needs a real migration and a check of the data first.

- `results.swimmer_id`, `results.discipline_id`, `results.course_id` are nullable foreign keys.
- `results.split_time`, `results.relay_part`, `results.improvement`, `results.comparison_to_best`, `results.points`, `results.age_at_result` are nullable.
- `swimmers.sex` and the three `show_in_*` flags are nullable.
- `competitions` flags such as `has_plan`, `elapsed`, `masters` are nullable.
- `groups.yarmill_group_id` and `swimmers.yarmill_user_id` are nullable; `NULL` means "not synced to Yarmill".

## Schema changes

Models and the database must match after every change. The autogenerate output on this project also shows drift left from an earlier SQLite database (indexes with auto-generated names, `BIGINT` ids, unnamed constraints). Review each generated migration by hand and remove the drift before applying it.
