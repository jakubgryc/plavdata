from app.schemas.base import CamelModel


class MetricPair(CamelModel):
    current: int
    previous: int


class DashboardMetrics(CamelModel):
    total_starts: MetricPair
    total_meets: MetricPair
    club_records: MetricPair
    personal_bests: MetricPair


class TopSwimmer(CamelModel):
    rank: int
    swimmer_id: int
    name: str
    surname: str
    discipline: str
    points: int | None
    time: int


class RecordSwim(CamelModel):
    result_id: int
    name: str
    surname: str
    swimmer_id: int
    discipline: str
    time: int
    date: str | None
    pool_length: int
    is_current: bool
    age_categories: list[str]


class DashboardStats(CamelModel):
    period_type: str
    current_period: str
    previous_period: str
    stats: DashboardMetrics
    top_men: list[TopSwimmer]
    top_women: list[TopSwimmer]
    recent_records: list[RecordSwim]
    oldest_records: list[RecordSwim]
