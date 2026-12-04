from datetime import datetime

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CspsModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="ignore",
    )


class CspsResult(CspsModel):
    output_id: str
    user_id: int
    first_name: str
    last_name: str
    birth_year: int
    club_abbrev: str
    discipline_name: str
    time: int
    pool_length: int
    points: int | None = None
    date: datetime
    location: str | None = None
    split_time: bool | None = None
    relay_part: bool | None = None
    masters: bool | None = None
    # Not present in the statistics payload; computed later by calculate_improvements.
    improvement: bool | None = None
    comparison_to_best: int | None = None


class CspsResultsPage(CspsModel):
    number_of_results: int = 0
    page: int
    per_page: int
    public_statistic_dtos: list[CspsResult] = []


class CspsCompetitionTag(CspsModel):
    competition_tag_id: int
    title: str
    key: str


class CspsCompetition(CspsModel):
    competition_id: int
    title: str
    description: str | None = None
    sport: int | None = None
    start_date: datetime
    end_date: datetime
    location: str | None = None
    location_region: str | None = None
    club_id: int | None = None
    competition_state: str | None = None
    pool_length: int | None = None
    competition_tags: list[CspsCompetitionTag] = []
    has_plan: bool | None = False
    has_results: bool | None = False
    plan_file_name: str | None = None
    results_file_name: str | None = None
    stopwatch_type: str | None = None
    elapsed: bool | None = False
    irregular_pool: bool | None = False
    masters: bool | None = False


class CspsMembership(CspsModel):
    club_id: int | None = None
    club_abbrev: str | None = None
    club_name: str | None = None
    membership_start: datetime | None = None
    membership_end: datetime | None = None


class CspsUserProfile(CspsModel):
    user_id: int
    first_name: str
    last_name: str
    sex: str
    birth_year: int
    membership_history: list[CspsMembership] = []
