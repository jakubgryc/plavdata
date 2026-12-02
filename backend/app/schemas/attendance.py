from datetime import date, datetime

from app.schemas.attendance_admin import SeasonOut
from app.schemas.base import ApiModel


class ScheduleSlot(ApiModel):
    weekday: int
    start_time: str
    end_time: str


class ContextGroup(ApiModel):
    id: int
    display_name_cs: str
    schedule: list[ScheduleSlot]


class ContextOut(ApiModel):
    season: SeasonOut | None
    groups: list[ContextGroup]


class SwimmerBrief(ApiModel):
    id: int
    name: str
    surname: str


class AttendanceEntry(ApiModel):
    swimmer_id: int
    present: bool


class TrainingOut(ApiModel):
    total_meters: int | None
    drill_meters: int | None
    kick_meters: int | None
    description: str | None
    duration_minutes: int | None
    saved_by_name: str
    saved_at: datetime
    attendance: list[AttendanceEntry]


class DayOut(ApiModel):
    date: date
    is_training_day: bool
    schedule: ScheduleSlot | None
    swimmers: list[SwimmerBrief]
    training: TrainingOut | None


class SaveDayIn(ApiModel):
    group_id: int
    date: date
    attendance: list[AttendanceEntry]
    total_meters: int | None = None
    drill_meters: int | None = None
    kick_meters: int | None = None
    description: str | None = None
    duration_minutes: int | None = None


class WeekDayOut(ApiModel):
    date: date
    is_training_day: bool
    schedule: ScheduleSlot | None
    filled: bool
    present_count: int | None
    saved_by_name: str | None
    saved_at: datetime | None
    attendance: list[AttendanceEntry]


class ImportSource(ApiModel):
    group_id: int
    display_name_cs: str


class WeekOut(ApiModel):
    swimmers: list[SwimmerBrief]
    days: list[WeekDayOut]
