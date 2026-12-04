# Domain rules

These rules are the part of the app that is easy to break silently. Where a rule has a single source in code, that file is named. Change the rule there and nowhere else.

## Units and codes

- **Times are integer milliseconds** (`results.time`, `personal_bests.time`).
- **DNF threshold**: `DNF_THRESHOLD = 3600000` ms (`app/constants.py`). Times at or above it are excluded from records and progression.
- **Stroke codes**: `K` freestyle (kraul), `Z` backstroke (znak), `P` breaststroke (prsa), `M` butterfly (motýlek), `O` individual medley (polohový). Defined in `app/constants.py`.
- **Discipline codes**: the database stores `"100 K"`; the API and frontend show `"100 VZ"` for freestyle (*volný způsob*). Conversion happens only in `app/domain/disciplines.py` (`to_display_code`, `to_db_code`) and `display_code_expression` in `app/services/common.py` for SQL.
- **Pool length**: course 25 (`SCM`) or 50 (`LCM`).
- **Excluded locations**: results at `EXCLUDED_COMPETITION_LOCATIONS` (currently `Bohumín`) are left out of statistics, counts, records and progression.

## Age and age categories

- `results.age_at_result` is stored when the result is synced: result year minus birth year. Always filter by this column; never recompute an age from birth years.
- Categories are rows in `age_categories` (`init_db`): `9`, `10`, `11`, `12`, `13`, `14` (each a maximum age), `junior` (up to 18) and `open` (up to 99). A category includes every result with `age_at_result <= max_age`.
- The statistics endpoint's `junior` filter is 15 to 18 (`app/api/results.py`).

## Club records

- `RECORD_DISCIPLINES` and `EXCLUDED_DISCIPLINE_COURSES` in `app/domain/record_rules.py` define which discipline and course combinations have records.
- A club record for a category is the fastest eligible result. Ties are broken by: lower time, then earlier date, then lower `age_at_result`, then lower id. An equal later time never takes the record.
- `update_club_records()` (`app/services/update_club_records.py`) is set-based: one window-function query per course picks the winners, and existing `club_records` rows are reconciled in Python.
- A swim that is the record in several categories is one result with several `club_records` rows.

## Progression

- `get_record_progression` (`app/services/results.py`) walks the eligible results in `(date, id)` order. A step is a result strictly faster than every eligible result before it.
- Within one date, the order is by id. ČSPS gives no finer time signal.
- Progression is computed on the fly. Nothing is stored.
- `get_club_records` and the dashboard reuse the same step logic. `_fetch_record_steps` runs once per dashboard request; the period counts are derived from it in Python.

## Record chances

`GET /api/swimmers/{id}/profile` returns `recordChances` (`get_swimmer_record_chances`, `app/services/swimmer_profile.py`):

- Only records of the swimmer's own sex are considered.
- `pbTime` is the swimmer's best time that was eligible for the record's category, meaning swum at an age at or below that category's maximum. For an aged-out category this is the historical PB.
- `beatable` is `false` when the category's maximum age is below the swimmer's current age.
- `holdsRecord` is `true` when the swimmer is the current holder.
- `gap` is `pbTime - recordTime` in milliseconds. A record falls only to a strictly faster time.
- Entries with no eligible time have `pbTime` and `gap` set to `null`.

## Personal bests and improvements

- A personal best is the fastest result under the DNF threshold per swimmer, discipline and course (`update_personal_bests`). On an equal time the most recent date is used. The `show_in_personal_bests` flag is not applied here; it only decides which swimmers the PB endpoints list.
- `calculate_improvements` sets `improvement = true` for each result that beats the swimmer's previous best. The first swim in a discipline gets the sentinel `FIRST_TIME_SENTINEL_MS` (4 500 000 ms) as `comparison_to_best`, because there is no earlier time to compare with.
- Split times and relay legs have `split_time` or `relay_part` set. Most statistics filter them out.

## Attendance

- A season runs from its start date to its end date. Seasons may not overlap (`services/attendance_admin.py`).
- A training is unique per group and date. Its `season_id` is set when the row is created.
- Attendance is `present` or absent per swimmer per training.
- `saved_at` is stored with a timezone (UTC) and shown in the frontend in local time.

## Morning groups and Yarmill

Morning groups (`Group.is_morning_group`) sync to Yarmill per swimmer, not group-wide. Their plan is written before the regular groups are copied, because the group copy overwrites per-swimmer cells. The rules are in `app/services/yarmill_sync.py` and [integrations.md](integrations.md).
