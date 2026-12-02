from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.services.competition import get_competition_detail, list_competitions
from app.db import get_db
from app.schemas.competitions import (
    CompetitionDetailResponse,
    CompetitionListItemOut,
)

router = APIRouter(
    prefix="/competitions",
    tags=["competitions"],
)


@router.get(
    "",
    summary="List competitions with club swimmer results for a given year",
    response_model=list[CompetitionListItemOut],
)
async def get_competitions(
    year: int = Query(default=None, description="Filter by year (defaults to current year)"),
    db: Session = Depends(get_db),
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
async def get_competition(
    competition_id: int,
    db: Session = Depends(get_db),
):
    """Return full detail for a competition including all club swimmer results."""
    data = get_competition_detail(db, competition_id)
    if data is None:
        raise HTTPException(
            status_code=404,
            detail="Competition not found or no club swimmers participated",
        )
    return data
