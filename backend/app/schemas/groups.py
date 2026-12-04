from app.schemas.base import ApiModel


class GroupOut(ApiModel):
    id: int
    name: str
    display_name_cs: str
    display_order: int
    swimmer_count: int
    yarmill_group_id: int | None
    is_morning_group: bool


class GroupDetail(ApiModel):
    id: int
    name: str
    display_name_cs: str
    display_order: int
    swimmer_count: int
    active_swimmer_count: int
    yarmill_group_id: int | None
    is_morning_group: bool


class CreateGroupRequest(ApiModel):
    name: str
    display_name_cs: str


class UpdateGroupRequest(ApiModel):
    name: str | None = None
    display_name_cs: str | None = None
    # Explicit null clears the mapping — the handler checks model_fields_set.
    yarmill_group_id: int | None = None
    is_morning_group: bool | None = None


class ReorderGroupsRequest(ApiModel):
    # Group ids in the desired display order (first = position 0)
    ordered_ids: list[int]


class SwimmerInGroup(ApiModel):
    id: int
    name: str
    surname: str
    birth_year: int
    sex: str
    membership_end: str | None = None
