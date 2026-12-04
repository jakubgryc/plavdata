from datetime import date

from app.schemas.base import ApiModel


class SeasonOut(ApiModel):
    id: int
    name: str
    start_date: date
    end_date: date


class SeasonIn(ApiModel):
    name: str
    start_date: date
    end_date: date


class SeasonMemberOut(ApiModel):
    id: int
    name: str
    surname: str
    birth_year: int


class MembersIn(ApiModel):
    swimmer_ids: list[int]


class ScheduleSlotOut(ApiModel):
    weekday: int
    start_time: str
    end_time: str


class ScheduleIn(ApiModel):
    slots: list[ScheduleSlotOut]


class CoachOut(ApiModel):
    id: int
    username: str
    is_active: bool


class CoachesIn(ApiModel):
    user_ids: list[int]


class GroupOut(ApiModel):
    id: int
    name: str
    display_name_cs: str
