# Data pipeline

Results come from the public (unofficial) ČSPS REST API at `vysledky.czechswimming.cz`. The URLs are built in `app/integrations/csps/urls.py`, and the HTTP client is in `app/integrations/csps/client.py`.

Each step depends on the ones before it. Run them in this order.

| # | Step | Command | What it does |
|---|---|---|---|
| 0 | Init (once) | `python -m app.jobs.init_db` | Creates the static rows: age categories, courses, disciplines, the `api_syncs` row. `--drop-all` drops the tables first. |
| 1 | Competition tags | `python -m app.jobs.sync_competition_tags` | Stores CSPS competition tags. Must run before step 2, because a competition with an unknown tag fails the whole sync. |
| 2 | Competitions | `python -m app.jobs.sync_competitions [--year Y [--month M]] [--create-tables]` | Stores competitions per year, from 2002 to the current year when no year is given. |
| 3 | Results | `python -m app.jobs.sync_results [--after YYYY-MM-DD] [--before YYYY-MM-DD]` | Stores the club's results per discipline and gender. Creates `Swimmer` rows for unknown ČSPS ids by fetching their profile. |
| 4 | Link results to competitions | `python -m app.jobs.link_results_to_competitions` | Sets `results.competition_id` by matching location and date. |
| 5 | Improvements | `python -m app.jobs.calculate_improvements` | Recomputes `improvement` and `comparison_to_best` for each swimmer, discipline and course. |
| 6 | Personal bests | `python -m app.services.update_personal_bests [--create-tables]` | Recomputes the `personal_bests` table. |
| 7 | Club records | `python -m app.services.update_club_records` | Recomputes the `club_records` table. |

Run the commands from `backend/`, inside the environment that `uv` manages (`uv run python -m ...`). The variables from the root `.env` must be exported first (see [README.md](README.md)).

## Sync details

- **Pagination.** Results are fetched in pages of 100 (`PER_PAGE` in `app/jobs/sync_results.py`). The page iterator is shared by the CLI and the SSE stream.
- **Duplicates.** A result is skipped when a row with the same swimmer, time, discipline, course, location, output id, split and relay flags, date and points already exists. The check runs once per page.
- **Unknown discipline or pool length.** The row is skipped with a warning. The job continues.
- **Fetch errors.** A failed request raises. The CLI stops with the error; the SSE stream reports it as an `error` event.
- **Throttling.** `wait_random` (`app/jobs/utils.py`) adds random pauses between requests, as required by the API etiquette.
- **Watermarks.** The `api_syncs` table exists and `init_db` creates its row, but no job reads or writes it. Jobs take explicit `--after`/`--before` dates instead.

## Admin Control Center

The admin UI triggers the same jobs over HTTP (`app/api/admin.py`):

| Endpoint | Job | Response |
|---|---|---|
| `POST /api/admin/sync/competitions` | `sync_competitions_generator` | SSE stream |
| `POST /api/admin/sync/results` | `sync_results_generator` | SSE stream |
| `POST /api/admin/sync/link-results` | `link_results_to_competitions` | JSON |
| `POST /api/admin/sync/calculate-improvements` | `calculate_improvements` | JSON |
| `POST /api/admin/sync/update-pbs` | `update_personal_bests` | JSON |
| `POST /api/admin/sync/update-club-records` | `update_club_records` | JSON |

SSE events are JSON objects with `status` (`syncing`, `success` or `error`), `synced_count` and a Czech `message`. The SSE generators own their database sessions.

`calculate_improvements` and `update_club_records` re-raise on failure, so their endpoints return an error instead of reporting success. Check the other jobs before relying on this for them.

## Yarmill

Yarmill is a separate system (see [integrations.md](integrations.md)). Its sync is not part of this pipeline. It is triggered from the admin UI through `/api/yarmill/*`.
