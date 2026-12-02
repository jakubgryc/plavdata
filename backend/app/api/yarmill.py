"""
Admin-only endpoints syncing plavdata trainings and attendance to Yarmill (ČSPS).

Endpoints are plain `def` so the blocking `requests` calls run in the
threadpool. Business logic lives in app/services/yarmill_sync.py.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_admin
from app.db import get_db
from app.models import User
from app.schemas.yarmill import (
    CopyRealityRequest,
    CopyRealityResponse,
    SyncAttendanceRequest,
    SyncAttendanceResponse,
    SyncPlanRequest,
    SyncPlanResponse,
)
from app.services import yarmill_sync
from app.services.yarmill_sync import YarmillSyncError

router = APIRouter(tags=["yarmill"], prefix="/yarmill")


@router.post("/sync-plan", response_model=SyncPlanResponse)
def sync_plan(
    payload: SyncPlanRequest,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """Sync a group's week plan to Yarmill (grid cells + publish copy)."""
    try:
        return yarmill_sync.sync_plan(db, payload)
    except YarmillSyncError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/sync-attendance", response_model=SyncAttendanceResponse)
def sync_attendance(
    payload: SyncAttendanceRequest,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """Sync one day's attendance to Yarmill (regular group or whole-club morning)."""
    try:
        return yarmill_sync.sync_attendance(db, payload)
    except YarmillSyncError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/copy-attendance-to-reality", response_model=CopyRealityResponse)
def copy_attendance_to_reality(
    payload: CopyRealityRequest,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """Finalize a week: copy the saved attendance into the swimmers' Reality."""
    try:
        return yarmill_sync.copy_attendance_to_reality(db, payload)
    except YarmillSyncError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
