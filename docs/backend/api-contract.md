# API contract

Every route is mounted under `/api` (`app/core/routers.py`). The table is generated from the router source, so it lists what the code declares. Use the running app's `/openapi.json` for the exact schemas.

## Auth column

- **public**: no token.
- **coach/admin**: any logged-in active user (`CurrentUser`).
- **admin**: admin role required (`AdminUser`).

An empty response model means the endpoint returns a plain dict, a status only (204), or a streamed SSE response.

## Casing: the frontend depends on it

Response and request field names are **per model**, and the frontend types in `frontend/src/schema/` follow them:

- Models built with `CamelModel` (`app/schemas/base.py`) are **camelCase** on the wire, for example `birthYear`, `pbTime`, `ageCategories`.
- Models built with `ApiModel` are **snake_case** on the wire, for example `birth_year`, `group_id`, `personal_bests`.

Do not change a model's base class without checking the frontend type for it. Changing casing is a breaking change and needs a coordinated frontend change.

## Routes

| Method | Path | Auth | Response model |
|---|---|---|---|
| GET | `/api/admin/swimmers` | coach/admin | PaginatedSwimmersResponse |
| PATCH | `/api/admin/swimmers/bulk` | admin |  |
| PATCH | `/api/admin/swimmers/{swimmer_id}` | admin |  |
| POST | `/api/admin/sync/results` | admin |  |
| POST | `/api/admin/sync/competitions` | admin |  |
| POST | `/api/admin/sync/link-results` | admin |  |
| POST | `/api/admin/sync/calculate-improvements` | admin |  |
| POST | `/api/admin/sync/update-pbs` | admin |  |
| POST | `/api/admin/sync/update-club-records` | admin |  |
| GET | `/api/admin/users` | admin | list[AdminUserOut] |
| POST | `/api/admin/users/{user_id}/approve` | admin | AdminUserOut |
| DELETE | `/api/admin/users/{user_id}` | admin |  |
| POST | `/api/admin/users/{user_id}/reset-password` | admin |  |
| GET | `/api/admin/seasons` | admin | list[SeasonOut] |
| POST | `/api/admin/seasons` | admin | SeasonOut |
| PUT | `/api/admin/seasons/{season_id}` | admin | SeasonOut |
| DELETE | `/api/admin/seasons/{season_id}` | admin |  |
| POST | `/api/admin/seasons/{season_id}/copy-from/{source_id}` | admin |  |
| GET | `/api/admin/seasons/{season_id}/groups` | admin | list[GroupOut] |
| GET | `/api/admin/seasons/{season_id}/groups/{group_id}/members` | admin | list[SeasonMemberOut] |
| PUT | `/api/admin/seasons/{season_id}/groups/{group_id}/members` | admin | list[SeasonMemberOut] |
| GET | `/api/admin/seasons/{season_id}/groups/{group_id}/schedule` | admin | list[ScheduleSlotOut] |
| PUT | `/api/admin/seasons/{season_id}/groups/{group_id}/schedule` | admin | list[ScheduleSlotOut] |
| GET | `/api/admin/seasons/{season_id}/groups/{group_id}/coaches` | admin | list[CoachOut] |
| PUT | `/api/admin/seasons/{season_id}/groups/{group_id}/coaches` | admin | list[CoachOut] |
| GET | `/api/attendance/context` | coach/admin | ContextOut |
| GET | `/api/attendance/day` | coach/admin | DayOut |
| PUT | `/api/attendance/day` | coach/admin | DayOut |
| GET | `/api/attendance/import-sources` | coach/admin | list[ImportSource] |
| GET | `/api/attendance/week` | coach/admin | WeekOut |
| POST | `/api/auth/login` | public | LoginResponse |
| GET | `/api/auth/me` | coach/admin | UserResponse |
| POST | `/api/auth/register` | public |  |
| POST | `/api/auth/change-password` | coach/admin |  |
| POST | `/api/auth/forgot-password` | public |  |
| GET | `/api/competitions` | public | list[CompetitionListItemOut] |
| GET | `/api/competitions/{competition_id}` | public | CompetitionDetailResponse |
| GET | `/api/stats/dashboard` | public | DashboardStats |
| GET | `/api/admin/groups` | coach/admin | list[GroupOut] |
| PATCH | `/api/admin/groups/reorder` | admin |  |
| GET | `/api/admin/groups/{group_id}` | coach/admin | GroupDetail |
| GET | `/api/admin/groups/{group_id}/swimmers` | coach/admin | list[SwimmerInGroup] |
| POST | `/api/admin/groups` | admin | GroupOut |
| PATCH | `/api/admin/groups/{group_id}` | admin | GroupOut |
| DELETE | `/api/admin/groups/{group_id}` | admin |  |
| DELETE | `/api/admin/groups/{group_id}/swimmers/{swimmer_id}` | admin |  |
| POST | `/api/personal_bests` | public | list[PersonalBestOut] |
| GET | `/api/personal_bests/groups` | public | list[PBGroupOut] |
| GET | `/api/personal_bests/grouped` | public | list[SwimmerPersonalBestOut] |
| GET | `/api/personal_bests/swimmer/{swimmer_id}` | public |  |
| GET | `/api/personal_bests/swimmer/{swimmer_id}/discipline/{discipline_id}` | public |  |
| GET | `/api/personal_bests/swimmer/{swimmer_id}/discipline/{discipline_id}/course/{course}` | public |  |
| POST | `/api/results/compare` | public | list[SwimmerResultOut] |
| GET | `/api/results/record-progression` | public | list[RecordProgressionStepOut] |
| GET | `/api/results/club-records` | public | list[ClubRecordOut] |
| GET | `/api/results/record-holders` | public | list[RecordHolderOut] |
| GET | `/api/results/statistics` | public | PaginatedSwimmerResultRowOut |
| GET | `/api/swimmers` | public | list[BaseSwimmerOut] |
| GET | `/api/swimmers/grouped` | public | list[GroupedSwimmersOut] |
| GET | `/api/swimmers/{swimmer_id}/profile` | public | SwimmerProfileResponse |
| GET | `/api/swimmers/search` | public | list[SwimmerSearchResult] |
| POST | `/api/utils/best-relay` | public | BestRelayResponse |
| POST | `/api/utils/equal-relays` | public | EqualRelaysResponse |
| POST | `/api/yarmill/sync-plan` | admin | SyncPlanResponse |
| POST | `/api/yarmill/sync-attendance` | admin | SyncAttendanceResponse |
| POST | `/api/yarmill/copy-attendance-to-reality` | admin | CopyRealityResponse |

Additional notes:

- `POST /api/auth/login` is rate limited (10/minute). `POST /api/utils/*` are rate limited (20/minute).
- Coach-facing attendance endpoints check group access per request; admins bypass the check.
- Admin sync endpoints that return SSE use `text/event-stream`; see [data-pipeline.md](data-pipeline.md).
