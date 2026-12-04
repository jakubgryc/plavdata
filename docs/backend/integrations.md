# Integrations

Two external systems. Both are reached over HTTP with `requests`, and both are unofficial or undocumented from our side.

## ČSPS (Czech Swimming Association)

Public REST API at `https://vysledky.czechswimming.cz/cz.zma.csps.portal.rest/api/public`.

| Code | Purpose |
|---|---|
| `integrations/csps/urls.py` | URL builders: `competitions_url(year)`, `results_url(...)`, `user_profile_url(id)`, plus the tags URL and the referers |
| `integrations/csps/client.py` | `fetch_results_page`, `fetch_competitions`, `fetch_competition_tags`, `fetch_user_profile`. Each returns validated models and raises on HTTP errors. |
| `integrations/csps/schemas.py` | Payload models: `CspsResult`, `CspsResultsPage`, `CspsCompetition`, `CspsCompetitionTag`, `CspsUserProfile`, `CspsMembership` |
| `integrations/csps/config.py` | `HEADERS` (browser-like headers, `Referer` set per request), `DATA_DIR` |
| `integrations/csps/profile.py` | `get_swimmer_profile` and `parse_swimmer_data`: the swimmer-creation path used by `sync_results` |

Rules that the API requires:

- Every request sends a `Referer` header. The client sets it per endpoint.
- Requests are throttled. Jobs call `wait_random` between requests (`app/jobs/utils.py`).
- The statistics endpoint is filtered by `clubAbbrevs`, which comes from `TARGET_CLUB`.

Payload notes:

- Statistics rows (`publicStatisticDtos`) carry `outputId`, `userId`, `disciplineName`, `poolLength`, `time`, `date`, `location`, `splitTime`, `relayPart`, `points`. They do not carry `improvement` or `comparisonToBest`; those are computed later by `calculate_improvements`, so the models make them optional.
- Competitions carry `competitionTags` (a list of tags) and flags such as `hasResults`. A tag that is not in `competition_tags` makes the competition sync fail, which is why tags are synced first.

Known leftover: `integrations/csps/profile.py` still builds its own profile URL with its own constant instead of using `urls.py`, and it still imports `SwimmerData` from `app/jobs/utils.py`. Both are scheduled to be moved.

## Yarmill (ČSPS training system)

Reverse-engineered from the web application's traffic. The notes are in `Yarmill.md` at the repository root.

| Code | Purpose |
|---|---|
| `integrations/yarmill/client.py` | `YarmillClient`: five POST endpoints, and `YarmillError` with Czech messages |
| `integrations/yarmill/constants.py` | Observed IDs: activity items, attendance items and values, attribute IDs, the plan state |
| `services/yarmill_sync.py` | Sync logic: plan, attendance and copy-to-reality, called by `api/yarmill.py` |

Client facts:

- The base URL is `YARMILL_API_BASE`. The bearer token comes with each request and is never stored.
- A 401 response raises `YarmillError` with the message that the token has expired.
- Each call has a 15 s timeout, followed by a short pause (`_INTER_REQUEST_DELAY`).
- Payload keys keep Yarmill's own casing, which is mixed. Do not rename them.
- The attendance payload's `Value` key is a guess (see the module docstring). Confirm against a real browser request before relying on it.

Sync rules (`services/yarmill_sync.py`):

- **Regular groups** write one group-wide plan cell per value per day, then copy the group plan to the swimmers (`FullOverwrite`). Before the copy, the swimmers see nothing.
- **Morning groups** (`Group.is_morning_group`) write per swimmer. Their `JZ_VODA` value is `2` when the swimmer's home group also trains that day, otherwise `1`.
- **Order matters.** Sync morning groups after the regular groups. The group copy can overwrite per-swimmer cells.
- **Attendance** for a regular group writes `ATTEND` or `EXCUSED` for the afternoon, and `FREE` for the morning unless the swimmer is on a morning list that day. Whole-club morning attendance is one call that combines all morning groups.
- **Copy to reality** finalises a week. Saved attendance is only a semi-state until it is copied.
- Swimmers and groups without a Yarmill ID are skipped and counted in the response's `details`.
