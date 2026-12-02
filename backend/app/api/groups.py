"""
Admin API endpoints for managing groups.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_admin, get_current_user
from app.db import get_db
from app.models import User
from app.schemas.groups import (
    CreateGroupRequest,
    GroupDetail,
    GroupOut,
    ReorderGroupsRequest,
    SwimmerInGroup,
    UpdateGroupRequest,
)
from app.services import groups as service

router = APIRouter(tags=["admin"], prefix="/admin/groups")


@router.get("", response_model=list[GroupOut])
async def get_all_groups(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Get all groups with swimmer counts.
    Requires authentication.
    """
    return service.list_groups(db)


@router.patch("/reorder")
async def reorder_groups(
    reorder_data: ReorderGroupsRequest,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """
    Set the display order of all groups at once.
    Body contains the group ids in the desired order.
    Requires authentication.
    """
    service.reorder_groups(db, reorder_data)
    return {"message": "Group order updated successfully"}


@router.get("/{group_id}", response_model=GroupDetail)
async def get_group_detail(
    group_id: int,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Get detailed information about a group.
    Requires authentication.
    """
    return service.get_group_detail(db, group_id)


@router.get("/{group_id}/swimmers", response_model=list[SwimmerInGroup])
async def get_group_swimmers(
    group_id: int,
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """
    Get all swimmers in a group.
    Requires authentication.
    """
    return service.get_group_swimmers(db, group_id)


@router.post("", response_model=GroupOut)
async def create_group(
    create_data: CreateGroupRequest,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """
    Create a new group.
    Requires authentication.
    """
    return service.create_group(db, create_data)


@router.patch("/{group_id}", response_model=GroupOut)
async def update_group(
    group_id: int,
    update_data: UpdateGroupRequest,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """
    Update a group's information.
    Requires authentication.
    """
    return service.update_group(db, group_id, update_data)


@router.delete("/{group_id}")
async def delete_group(
    group_id: int,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """
    Delete a group.
    Requires authentication.
    Cannot delete groups that have swimmers assigned.
    """
    service.delete_group(db, group_id)
    return {"message": "Group deleted successfully"}


@router.delete("/{group_id}/swimmers/{swimmer_id}")
async def remove_swimmer_from_group(
    group_id: int,
    swimmer_id: int,
    _current_user: Annotated[User, Depends(get_current_admin)],
    db: Session = Depends(get_db),
):
    """
    Remove a swimmer from a group.
    Sets group_id to NULL and visibility flags to False.
    Requires authentication.
    """
    service.remove_swimmer_from_group(db, group_id, swimmer_id)
    return {"message": "Swimmer removed from group successfully"}
