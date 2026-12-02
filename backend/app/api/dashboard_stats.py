from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import DbSession
from app.schemas.stats import DashboardStats
from app.services.stats import PeriodType, get_dashboard_stats

router = APIRouter(
    prefix="/stats",
    tags=["dashboard"],
)


@router.get("/dashboard", response_model=DashboardStats)
def dashboard_stats(
    db: DbSession,
    period_type: Annotated[
        PeriodType,
        Query(description="Filter by 'year' (calendar year) or 'season' (Sep 1 - Aug 31)"),
    ] = PeriodType.YEAR,
):
    """Get dashboard statistics for the home page."""
    return get_dashboard_stats(db, period_type)
