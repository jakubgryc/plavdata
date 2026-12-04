from datetime import date, datetime

from app.models import Swimmer
from app.schemas.base import ApiModel


class SwimmerAdminOut(ApiModel):
    id: int
    name: str
    surname: str
    birth_year: int
    group_id: int | None
    group_display_name: str | None
    sex: str
    membership_start: date | None
    membership_end: date | None
    is_active: bool
    show_in_comparison: bool
    show_in_personal_bests: bool
    show_in_relay_builder: bool
    yarmill_user_id: int | None

    @classmethod
    def from_swimmer(cls, swimmer: Swimmer, group_display_name: str | None = None):
        """Create SwimmerAdminOut with is_active calculated."""
        is_active = swimmer.membership_end is None or swimmer.membership_end >= date.today()
        return cls(
            id=swimmer.id,
            name=swimmer.name,
            surname=swimmer.surname,
            birth_year=swimmer.birth_year,
            group_id=swimmer.group_id,
            group_display_name=group_display_name,
            sex=swimmer.sex,
            membership_start=swimmer.membership_start,
            membership_end=swimmer.membership_end,
            is_active=is_active,
            show_in_comparison=swimmer.show_in_comparison,
            show_in_personal_bests=swimmer.show_in_personal_bests,
            show_in_relay_builder=swimmer.show_in_relay_builder,
            yarmill_user_id=swimmer.yarmill_user_id,
        )


class PaginatedSwimmersResponse(ApiModel):
    swimmers: list[SwimmerAdminOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class UpdateSwimmerRequest(ApiModel):
    group_id: int | None = None
    show_in_comparison: bool | None = None
    show_in_personal_bests: bool | None = None
    show_in_relay_builder: bool | None = None
    # Explicit null clears the mapping — handlers check model_fields_set, not the value.
    yarmill_user_id: int | None = None


class SwimmerUpdateItem(ApiModel):
    swimmer_id: int
    updates: UpdateSwimmerRequest


class BulkUpdateSwimmersRequest(ApiModel):
    updates: list[SwimmerUpdateItem]


class BulkUpdateError(ApiModel):
    swimmer_id: int
    error: str


class BulkUpdateSwimmersResponse(ApiModel):
    success_count: int
    error_count: int
    updated_swimmers: list[SwimmerAdminOut]
    errors: list[BulkUpdateError]


class SyncResultsRequest(ApiModel):
    after_date: str
    before_date: str


class SyncCompetitionsRequest(ApiModel):
    year: int | None = None
    month: int | None = None  # 1-12, only valid together with year


class AdminUserOut(ApiModel):
    id: int
    username: str
    email: str | None
    role: str
    is_active: bool
    created_at: datetime
