from datetime import date

from app.schemas.base import ApiModel


class SyncPlanRequest(ApiModel):
    group_id: int
    week_start: date
    # Days to sync (cells + publish copy); None/empty = the whole week.
    days: list[date] | None = None
    yarmill_token: str


class SyncPlanResponse(ApiModel):
    synced_days: int
    skipped_swimmers: int
    details: str


class SyncAttendanceRequest(ApiModel):
    group_id: int
    date: date
    yarmill_token: str


class CopyRealityRequest(ApiModel):
    group_id: int
    week_start: date
    yarmill_token: str


class CopyRealityResponse(ApiModel):
    details: str


class SyncAttendanceResponse(ApiModel):
    synced: int
    skipped: int
    details: str
