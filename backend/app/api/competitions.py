from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.core.deps import DbSession
from app.schemas.competitions import (
    CompetitionDetailResponse,
    CompetitionListItemOut,
)
from app.services.competition import get_competition_detail, list_competitions

router = APIRouter(
    prefix="/competitions",
    tags=["competitions"],
)


@router.get(
    "",
    summary="List competitions with club swimmer results for a given year",
    response_model=list[CompetitionListItemOut],
)
def get_competitions(
    db: DbSession,
    year: Annotated[
        int | None, Query(description="Filter by year (defaults to current year)")
    ] = None,
):
    """Return competitions for the given year where club swimmers have results, ordered newest first."""
    if year is None:
        year = date.today().year
    return list_competitions(db, year)


@router.get(
    "/{competition_id}",
    summary="Get competition detail",
    response_model=CompetitionDetailResponse,
)
def get_competition(
    db: DbSession,
    competition_id: int,
):
    """Return full detail for a competition including all club swimmer results."""
    data = get_competition_detail(db, competition_id)
    if data is None:
        raise HTTPException(
            status_code=404,
            detail="Competition not found or no club swimmers participated",
        )
    return data
