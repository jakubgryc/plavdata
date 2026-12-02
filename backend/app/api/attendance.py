"""
Coach-facing attendance API: context, day view/edit, week overview.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.models import User
from app.schemas.attendance import (
    ContextOut,
    DayOut,
    ImportSource,
    SaveDayIn,
    WeekOut,
)
from app.services import attendance as attendance_service
from app.services.errors import ServiceError

router = APIRouter(tags=["attendance"], prefix="/attendance")


def _http_error(exc: ServiceError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


@router.get("/context", response_model=ContextOut)
async def get_context(
    current_user: Annotated[User, Depends(get_current_user)],
    date: date | None = None,
    db: Session = Depends(get_db),
):
    """
    Return the current season and the groups visible to the user.
    Admins see all groups with schedule rows; coaches see only their assigned groups.
    Returns 200 with season=None when the date falls outside any season.
    """
    return attendance_service.get_context(db, current_user, date)


@router.get("/day", response_model=DayOut)
async def get_day(
    group_id: int,
    date: date,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Return the day view for a single group: schedule slot, swimmer list,
    and any saved training with attendance.
    """
    try:
        return attendance_service.get_day(db, current_user, group_id, date)
    except ServiceError as exc:
        raise _http_error(exc) from exc


@router.put("/day", response_model=DayOut)
async def save_day(
    payload: SaveDayIn,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Create or update a training day: upsert the Training row and replace
    all attendance entries. Single transaction; rolls back on any error.
    """
    try:
        return attendance_service.save_day(db, current_user, payload)
    except ServiceError as exc:
        raise _http_error(exc) from exc


@router.get("/import-sources", response_model=list[ImportSource])
async def get_import_sources(
    date: date,
    exclude_group_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Return groups (excluding exclude_group_id) that have a saved training
    on the given date and are accessible to the caller.
    Admins see all groups with a schedule that season; coaches see only
    their CoachGroup-assigned groups.
    """
    return attendance_service.get_import_sources(db, current_user, date, exclude_group_id)


@router.get("/week", response_model=WeekOut)
async def get_week(
    group_id: int,
    week_start: date,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Return a Mon–Sun week overview for a group. Season is resolved per day
    (the week may span two seasons). Days outside any season return empty data.
    """
    try:
        return attendance_service.get_week(db, current_user, group_id, week_start)
    except ServiceError as exc:
        raise _http_error(exc) from exc
