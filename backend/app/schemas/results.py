from datetime import datetime

from app.schemas.base import ApiModel, CamelModel
from app.schemas.common import CourseOut, DisciplineOut
from app.schemas.swimmers import SwimmerOut


class BaseResultOut(ApiModel):
    time: int
    comparison_to_best: int
    split_time: bool | None = None
    relay_part: bool | None = None
    improvement: bool | None = None
    competition_location: str | None = None
    date: datetime


class ResultOut(BaseResultOut):
    discipline: DisciplineOut
    course: CourseOut


class SwimmerResultOut(ApiModel):
    swimmer: SwimmerOut
    results: list[ResultOut]


class ComparisonRequest(ApiModel):
    swimmer_ids: list[int]
    discipline_code: str
    course: int | None = 25


class ClubRecordOut(CamelModel):
    discipline_code: str
    age_category: str
    swimmer_id: int
    name: str
    surname: str
    birth_year: int
    sex: str
    time: int
    age_at_result: int
    split_time: bool | None = None
    relay_part: bool | None = None
    competition_location: str | None = None
    date: datetime


class RecordProgressionStepOut(CamelModel):
    result_id: int
    swimmer_id: int
    name: str
    surname: str
    time: int
    previous_time: int | None = None
    age_at_result: int | None = None
    split_time: bool | None = None
    relay_part: bool | None = None
    competition_location: str | None = None
    date: datetime


class RecordHolderOut(CamelModel):
    swimmer_id: int
    name: str
    surname: str
    sex: str
    record_count: int
    record_count_25: int
    record_count_50: int


class SwimmerResultRowOut(CamelModel):
    result_id: int
    swimmer_id: int
    swimmer_name: str
    swimmer_surname: str
    split_time: bool
    relay_part: bool
    birth_year: int
    time: int
    points: int | None = None
    pool_length: int
    location: str | None = None
    date: datetime


class PaginatedSwimmerResultRowOut(CamelModel):
    total: int
    page: int
    page_limit: int
    results: list[SwimmerResultRowOut]
