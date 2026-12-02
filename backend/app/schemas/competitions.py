from app.schemas.base import CamelModel


class CompetitionInfoOut(CamelModel):
    id: int
    title: str
    start_date: str | None
    end_date: str | None
    location: str | None
    pool_length: int | None
    csps_competition_id: int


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


class CompetitionSwimmerResultOut(CamelModel):
    swimmer_id: int
    name: str
    surname: str
    birth_year: int
    results: list[CompetitionResultDetailOut]


class CompetitionDetailResponse(CamelModel):
    competition: CompetitionInfoOut
    swimmers: list[CompetitionSwimmerResultOut]
    total_starts: int
    total_personal_bests: int
    club_records_count: int


class CompetitionListItemOut(CamelModel):
    id: int
    title: str
    start_date: str | None
    end_date: str | None
    location: str | None
    pool_length: int | None
    csps_competition_id: int
    has_results: bool
