from datetime import datetime

from app.schemas.base import CamelModel
from app.schemas.swimmers import SwimmerBasicInfo


class SwimmerStats(CamelModel):
    total_starts: int
    year_starts: int
    total_competitions: int
    year_competitions: int
    year_personal_bests: int
    club_records: int


class TopResult(CamelModel):
    discipline: str
    time: int
    points: int
    date: str | None


class StartsByYear(CamelModel):
    year: int
    starts: int


class CompetitionResultDetailOut(CamelModel):
    discipline: str
    discipline_code: str
    time: int
    points: int | None
    improvement: bool
    comparison_to_best: int
    performance: float
    relay_part: bool
    club_record: bool


class CompetitionDetail(CamelModel):
    competition_id: int
    name: str
    date: str | None
    location: str
    pool_length: int | None = None
    results: list[CompetitionResultDetailOut]


class PersonalBestDetail(CamelModel):
    discipline: str
    code: str
    time: int
    split_time: bool
    relay_part: bool
    points: int | None
    date: str | None
    location: str | None


class PersonalBestsByCourse(CamelModel):
    pb25m: list[PersonalBestDetail]
    pb50m: list[PersonalBestDetail]


class StartsByStroke(CamelModel):
    K: int
    Z: int
    P: int
    M: int
    O: int  # noqa: E741 - the JSON key is the stroke code


class QuarterlyImprovement(CamelModel):
    quarter: str
    year: int
    quarter_num: int
    total_starts: int
    improvements: int
    improvement_rate: float


class RecordChanceOut(CamelModel):
    course_length: int
    discipline_code: str
    age_category: str
    max_age: int
    record_time: int
    holder_id: int
    holder_name: str
    holder_surname: str
    beatable: bool
    holds_record: bool
    pb_time: int | None = None
    gap: int | None = None


class SwimmerClubRecord(CamelModel):
    result_id: int
    course_length: int
    discipline_code: str
    age_categories: list[str]
    time: int
    date: datetime
    competition_location: str | None = None
    split_time: bool | None = None
    relay_part: bool | None = None


class SwimmerProfileResponse(CamelModel):
    basic_info: SwimmerBasicInfo
    stats: SwimmerStats
    top_results: list[TopResult]
    starts_by_year: list[StartsByYear]
    competitions: list[CompetitionDetail]
    personal_bests: PersonalBestsByCourse
    starts_by_stroke: StartsByStroke
    quarterly_improvements: list[QuarterlyImprovement]
    club_records: list[SwimmerClubRecord]
    record_chances: list[RecordChanceOut]
