from datetime import date

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import CoachGroup, Group, SeasonGroupMember, Swimmer, Training, TrainingSchedule
from app.schemas.groups import (
    CreateGroupRequest,
    GroupDetail,
    GroupOut,
    ReorderGroupsRequest,
    SwimmerInGroup,
    UpdateGroupRequest,
)
from app.services.errors import ServiceError


def _require_group(db: Session, group_id: int) -> Group:
    group = db.query(Group).filter(Group.id == group_id).first()
    if not group:
        raise ServiceError("Group not found", 404)
    return group


def _swimmer_count(db: Session, group_id: int) -> int:
    return db.query(Swimmer).filter(Swimmer.group_id == group_id).count()


def _group_out(group: Group, swimmer_count: int) -> GroupOut:
    return GroupOut(
        id=group.id,
        name=group.name,
        display_name_cs=group.display_name_cs,
        display_order=group.display_order,
        swimmer_count=swimmer_count,
        yarmill_group_id=group.yarmill_group_id,
        is_morning_group=group.is_morning_group,
    )


def list_groups(db: Session) -> list[GroupOut]:
    groups = db.query(Group).order_by(Group.display_order, Group.name).all()
    return [_group_out(group, _swimmer_count(db, group.id)) for group in groups]


def reorder_groups(db: Session, reorder_data: ReorderGroupsRequest) -> None:
    ordered_ids = reorder_data.ordered_ids

    if len(set(ordered_ids)) != len(ordered_ids):
        raise ServiceError("Duplicate group ids in ordered_ids", 400)

    groups_by_id = {group.id: group for group in db.query(Group).all()}

    if set(ordered_ids) != set(groups_by_id.keys()):
        raise ServiceError("ordered_ids must contain exactly all existing group ids", 400)

    for position, group_id in enumerate(ordered_ids):
        groups_by_id[group_id].display_order = position

    db.commit()


def get_group_detail(db: Session, group_id: int) -> GroupDetail:
    group = _require_group(db, group_id)

    today = date.today()
    active_swimmer_count = (
        db.query(Swimmer)
        .filter(Swimmer.group_id == group.id)
        .filter((Swimmer.membership_end.is_(None)) | (Swimmer.membership_end >= today))
        .count()
    )

    return GroupDetail(
        id=group.id,
        name=group.name,
        display_name_cs=group.display_name_cs,
        display_order=group.display_order,
        swimmer_count=_swimmer_count(db, group.id),
        active_swimmer_count=active_swimmer_count,
        yarmill_group_id=group.yarmill_group_id,
        is_morning_group=group.is_morning_group,
    )


def get_group_swimmers(db: Session, group_id: int) -> list[SwimmerInGroup]:
    group = _require_group(db, group_id)

    swimmers = (
        db.query(Swimmer)
        .filter(Swimmer.group_id == group.id)
        .order_by(Swimmer.surname, Swimmer.name)
        .all()
    )

    return [
        SwimmerInGroup(
            id=swimmer.id,
            name=swimmer.name,
            surname=swimmer.surname,
            birth_year=swimmer.birth_year,
            sex=swimmer.sex,
            membership_end=swimmer.membership_end.isoformat() if swimmer.membership_end else None,
        )
        for swimmer in swimmers
    ]


def create_group(db: Session, create_data: CreateGroupRequest) -> GroupOut:
    if db.query(Group).filter(Group.name == create_data.name).first():
        raise ServiceError("Group with this name already exists", 400)

    max_order = db.query(func.max(Group.display_order)).scalar()
    next_order = 0 if max_order is None else max_order + 1

    new_group = Group(
        name=create_data.name,
        display_name_cs=create_data.display_name_cs,
        display_order=next_order,
    )

    db.add(new_group)
    db.commit()
    db.refresh(new_group)

    return _group_out(new_group, 0)


def update_group(db: Session, group_id: int, update_data: UpdateGroupRequest) -> GroupOut:
    group = _require_group(db, group_id)

    if update_data.name and update_data.name != group.name:
        if db.query(Group).filter(Group.name == update_data.name).first():
            raise ServiceError("Group with this name already exists", 400)
        group.name = update_data.name

    if update_data.display_name_cs:
        group.display_name_cs = update_data.display_name_cs

    if "yarmill_group_id" in update_data.model_fields_set:
        group.yarmill_group_id = update_data.yarmill_group_id

    if update_data.is_morning_group is not None:
        group.is_morning_group = update_data.is_morning_group

    db.commit()
    db.refresh(group)

    return _group_out(group, _swimmer_count(db, group.id))


def delete_group(db: Session, group_id: int) -> None:
    group = _require_group(db, group_id)

    swimmer_count = _swimmer_count(db, group.id)
    if swimmer_count > 0:
        raise ServiceError(
            f"Cannot delete group with {swimmer_count} swimmers assigned. Reassign swimmers first.",
            400,
        )

    if db.query(Training).filter(Training.group_id == group_id).first():
        raise ServiceError("Skupinu s uloženými tréninky nelze smazat.", 409)

    has_season_member = (
        db.query(SeasonGroupMember).filter(SeasonGroupMember.group_id == group_id).first()
    )
    has_schedule = db.query(TrainingSchedule).filter(TrainingSchedule.group_id == group_id).first()
    has_coach = db.query(CoachGroup).filter(CoachGroup.group_id == group_id).first()

    if has_season_member or has_schedule or has_coach:
        raise ServiceError(
            "Skupina má nastavení docházky (sezóny) — nejprve ho odstraňte.",
            409,
        )

    db.delete(group)
    db.commit()


def remove_swimmer_from_group(db: Session, group_id: int, swimmer_id: int) -> None:
    _require_group(db, group_id)

    swimmer = db.query(Swimmer).filter(Swimmer.id == swimmer_id).first()
    if not swimmer:
        raise ServiceError("Swimmer not found", 404)

    if swimmer.group_id != group_id:
        raise ServiceError("Swimmer is not in this group", 400)

    swimmer.group_id = None
    swimmer.show_in_personal_bests = False
    swimmer.show_in_relay_builder = False
    swimmer.show_in_comparison = False

    db.commit()
