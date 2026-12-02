"""
Admin API endpoints for managing seasons and attendance configuration.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_admin
from app.db import get_db
from app.models import User
from app.schemas.attendance_admin import (
    CoachesIn,
    CoachOut,
    GroupOut,
    MembersIn,
    ScheduleIn,
    ScheduleSlotOut,
    SeasonIn,
    SeasonMemberOut,
    SeasonOut,
)
from app.services import attendance_admin as service

router = APIRouter(tags=["admin-attendance"], prefix="/admin")

AdminUser = Annotated[User, Depends(get_current_admin)]


@router.get("/seasons", response_model=list[SeasonOut])
async def list_seasons(_current_user: AdminUser, db: Session = Depends(get_db)):
    """Return all seasons ordered by start_date ascending."""
    return service.list_seasons(db)


@router.post("/seasons", response_model=SeasonOut, status_code=201)
async def create_season(payload: SeasonIn, _current_user: AdminUser, db: Session = Depends(get_db)):
    """Create a new season with date-overlap and name-uniqueness checks."""
    return service.create_season(db, payload)


@router.put("/seasons/{season_id}", response_model=SeasonOut)
async def update_season(
    season_id: int,
    payload: SeasonIn,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """Update an existing season. Same validations, excluding self."""
    return service.update_season(db, season_id, payload)


@router.delete("/seasons/{season_id}", status_code=204)
async def delete_season(season_id: int, _current_user: AdminUser, db: Session = Depends(get_db)):
    """
    Delete a season. Blocked when trainings already exist for it.
    Config rows (SeasonGroupMember, TrainingSchedule, CoachGroup) cascade via FK.
    """
    service.delete_season(db, season_id)
    return None


@router.post("/seasons/{season_id}/copy-from/{source_id}", status_code=204)
async def copy_season_config(
    season_id: int,
    source_id: int,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """
    Copy configuration (members, schedule, coaches) from source season into
    target season. Idempotent: rows whose unique key already exists in the
    target are skipped.
    """
    service.copy_season_config(db, season_id, source_id)
    return None


@router.get("/seasons/{season_id}/groups", response_model=list[GroupOut])
async def list_season_groups(season_id: int, _current_user: AdminUser, db: Session = Depends(get_db)):
    """Return ALL groups ordered by display_order, regardless of config."""
    return service.list_season_groups(db, season_id)


@router.get(
    "/seasons/{season_id}/groups/{group_id}/members",
    response_model=list[SeasonMemberOut],
)
async def get_group_members(
    season_id: int,
    group_id: int,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """Return members of a season-group, joined with Swimmer, ordered by surname, name."""
    return service.get_group_members(db, season_id, group_id)


@router.put(
    "/seasons/{season_id}/groups/{group_id}/members",
    response_model=list[SeasonMemberOut],
)
async def put_group_members(
    season_id: int,
    group_id: int,
    payload: MembersIn,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """Full replace of season-group members in one transaction."""
    return service.put_group_members(db, season_id, group_id, payload)


@router.get(
    "/seasons/{season_id}/groups/{group_id}/schedule",
    response_model=list[ScheduleSlotOut],
)
async def get_group_schedule(
    season_id: int,
    group_id: int,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """Return training schedule slots for a season-group, ordered by weekday."""
    return service.get_group_schedule(db, season_id, group_id)


@router.put(
    "/seasons/{season_id}/groups/{group_id}/schedule",
    response_model=list[ScheduleSlotOut],
)
async def put_group_schedule(
    season_id: int,
    group_id: int,
    payload: ScheduleIn,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """Full replace of training schedule in one transaction."""
    return service.put_group_schedule(db, season_id, group_id, payload)


@router.get(
    "/seasons/{season_id}/groups/{group_id}/coaches",
    response_model=list[CoachOut],
)
async def get_group_coaches(
    season_id: int,
    group_id: int,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """Return coaches assigned to a season-group, joined to User, ordered by username."""
    return service.get_group_coaches(db, season_id, group_id)


@router.put(
    "/seasons/{season_id}/groups/{group_id}/coaches",
    response_model=list[CoachOut],
)
async def put_group_coaches(
    season_id: int,
    group_id: int,
    payload: CoachesIn,
    _current_user: AdminUser,
    db: Session = Depends(get_db),
):
    """Full replace of coach assignments in one transaction."""
    return service.put_group_coaches(db, season_id, group_id, payload)
