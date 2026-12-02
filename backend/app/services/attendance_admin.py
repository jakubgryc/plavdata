import re
from datetime import date

from sqlalchemy.orm import Session

from app.models import (
    CoachGroup,
    Group,
    Season,
    SeasonGroupMember,
    Swimmer,
    Training,
    TrainingSchedule,
    User,
    UserRole,
)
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
from app.services.errors import ServiceError
from sqlalchemy import delete, select

_TIME_RE = re.compile(r"^\d{2}:\d{2}$")


def get_season_for_date(db: Session, d: date) -> Season | None:
    return db.scalars(select(Season).where(Season.start_date <= d, Season.end_date >= d)).first()


def _require_season(db: Session, season_id: int) -> Season:
    season = db.scalars(select(Season).where(Season.id == season_id)).first()
    if not season:
        raise ServiceError("Sezóna nenalezena.", 404)
    return season


def _require_group(db: Session, group_id: int) -> Group:
    group = db.scalars(select(Group).where(Group.id == group_id)).first()
    if not group:
        raise ServiceError("Skupina nenalezena.", 404)
    return group


def _validate_season_dates(payload: SeasonIn) -> None:
    if payload.end_date <= payload.start_date:
        raise ServiceError("Konec sezóny musí být později než začátek.", 422)


def _check_duplicate_name(db: Session, name: str, exclude_id: int | None = None) -> None:
    query = select(Season).where(Season.name == name)
    if exclude_id is not None:
        query = query.filter(Season.id != exclude_id)
    if db.scalars(query).first() is not None:
        raise ServiceError("Sezóna s tímto názvem už existuje.", 409)


def _check_overlap(
    db: Session,
    start_date: date,
    end_date: date,
    exclude_id: int | None = None,
) -> None:
    query = select(Season).where(
        Season.start_date <= end_date,
        Season.end_date >= start_date,
    )
    if exclude_id is not None:
        query = query.filter(Season.id != exclude_id)
    if db.scalars(query).first() is not None:
        raise ServiceError("Sezóny se nesmí překrývat.", 409)


def _validate_time_value(value: str) -> None:
    if not _TIME_RE.match(value):
        raise ServiceError(f"Neplatný čas: {value}.", 422)
    hours, minutes = value.split(":")
    if int(hours) > 23 or int(minutes) > 59:
        raise ServiceError(f"Neplatný čas: {value}.", 422)


def _validate_schedule_slots(payload: ScheduleIn) -> None:
    seen_weekdays: set[int] = set()
    for slot in payload.slots:
        if slot.weekday < 1 or slot.weekday > 7:
            raise ServiceError(f"Neplatný den v týdnu: {slot.weekday}.", 422)
        _validate_time_value(slot.start_time)
        _validate_time_value(slot.end_time)
        if slot.end_time <= slot.start_time:
            raise ServiceError("Konec musí být později než začátek.", 422)
        if slot.weekday in seen_weekdays:
            raise ServiceError(f"Den v týdnu se opakuje: {slot.weekday}.", 422)
        seen_weekdays.add(slot.weekday)


def _season_group_members(db: Session, season_id: int, group_id: int) -> list[SeasonMemberOut]:
    rows = db.scalars(
        select(Swimmer)
        .join(SeasonGroupMember, SeasonGroupMember.swimmer_id == Swimmer.id)
        .where(SeasonGroupMember.season_id == season_id, SeasonGroupMember.group_id == group_id)
        .order_by(Swimmer.surname, Swimmer.name)
    ).all()
    return [
        SeasonMemberOut(id=s.id, name=s.name, surname=s.surname, birth_year=s.birth_year)
        for s in rows
    ]


def _group_schedule(db: Session, season_id: int, group_id: int) -> list[ScheduleSlotOut]:
    rows = db.scalars(
        select(TrainingSchedule)
        .where(TrainingSchedule.season_id == season_id, TrainingSchedule.group_id == group_id)
        .order_by(TrainingSchedule.weekday)
    ).all()
    return [
        ScheduleSlotOut(weekday=r.weekday, start_time=r.start_time, end_time=r.end_time)
        for r in rows
    ]


def _group_coaches(db: Session, season_id: int, group_id: int) -> list[CoachOut]:
    rows = db.scalars(
        select(User)
        .join(CoachGroup, CoachGroup.user_id == User.id)
        .where(
            CoachGroup.season_id == season_id,
            CoachGroup.group_id == group_id,
            User.role == UserRole.COACH.value,
        )
        .order_by(User.username)
    ).all()
    return [CoachOut(id=u.id, username=u.username, is_active=u.is_active) for u in rows]


def list_seasons(db: Session) -> list[SeasonOut]:
    seasons = db.scalars(select(Season).order_by(Season.start_date)).all()
    return [SeasonOut.model_validate(s) for s in seasons]


def create_season(db: Session, payload: SeasonIn) -> SeasonOut:
    _validate_season_dates(payload)
    _check_duplicate_name(db, payload.name)
    _check_overlap(db, payload.start_date, payload.end_date)

    season = Season(
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(season)
    db.commit()
    db.refresh(season)
    return SeasonOut.model_validate(season)


def update_season(db: Session, season_id: int, payload: SeasonIn) -> SeasonOut:
    season = _require_season(db, season_id)

    _validate_season_dates(payload)
    _check_duplicate_name(db, payload.name, exclude_id=season_id)
    _check_overlap(db, payload.start_date, payload.end_date, exclude_id=season_id)

    season.name = payload.name
    season.start_date = payload.start_date
    season.end_date = payload.end_date
    db.commit()
    db.refresh(season)
    return SeasonOut.model_validate(season)


def delete_season(db: Session, season_id: int) -> None:
    season = _require_season(db, season_id)

    has_trainings = db.scalars(select(Training).where(Training.season_id == season_id)).first()
    if has_trainings is not None:
        raise ServiceError("Sezónu s uloženými tréninky nelze smazat.", 409)

    db.delete(season)
    db.commit()


def copy_season_config(db: Session, season_id: int, source_id: int) -> None:
    if season_id == source_id:
        raise ServiceError("Nelze kopírovat sezónu do sebe sama.", 400)

    target = db.scalars(select(Season).where(Season.id == season_id)).first()
    source = db.scalars(select(Season).where(Season.id == source_id)).first()
    if not target or not source:
        raise ServiceError("Sezóna nenalezena.", 404)

    existing_member_keys = set(
        db.execute(
            select(SeasonGroupMember.group_id, SeasonGroupMember.swimmer_id).where(
                SeasonGroupMember.season_id == season_id
            )
        ).all()
    )
    source_members = db.scalars(
        select(SeasonGroupMember).where(SeasonGroupMember.season_id == source_id)
    ).all()
    for src in source_members:
        if (src.group_id, src.swimmer_id) not in existing_member_keys:
            db.add(
                SeasonGroupMember(
                    season_id=season_id,
                    group_id=src.group_id,
                    swimmer_id=src.swimmer_id,
                )
            )

    existing_schedule_keys = set(
        db.execute(
            select(TrainingSchedule.group_id, TrainingSchedule.weekday).where(
                TrainingSchedule.season_id == season_id
            )
        ).all()
    )
    source_schedules = db.scalars(
        select(TrainingSchedule).where(TrainingSchedule.season_id == source_id)
    ).all()
    for src in source_schedules:
        if (src.group_id, src.weekday) not in existing_schedule_keys:
            db.add(
                TrainingSchedule(
                    season_id=season_id,
                    group_id=src.group_id,
                    weekday=src.weekday,
                    start_time=src.start_time,
                    end_time=src.end_time,
                )
            )

    existing_coach_keys = set(
        db.execute(
            select(CoachGroup.group_id, CoachGroup.user_id).where(CoachGroup.season_id == season_id)
        ).all()
    )
    source_coaches = db.scalars(select(CoachGroup).where(CoachGroup.season_id == source_id)).all()
    for src in source_coaches:
        if (src.group_id, src.user_id) not in existing_coach_keys:
            db.add(
                CoachGroup(
                    season_id=season_id,
                    group_id=src.group_id,
                    user_id=src.user_id,
                )
            )

    db.commit()


def list_season_groups(db: Session, season_id: int) -> list[GroupOut]:
    _require_season(db, season_id)
    groups = db.scalars(select(Group).order_by(Group.display_order)).all()
    return [GroupOut.model_validate(g) for g in groups]


def get_group_members(db: Session, season_id: int, group_id: int) -> list[SeasonMemberOut]:
    _require_season(db, season_id)
    _require_group(db, group_id)
    return _season_group_members(db, season_id, group_id)


def put_group_members(
    db: Session, season_id: int, group_id: int, payload: MembersIn
) -> list[SeasonMemberOut]:
    _require_season(db, season_id)
    _require_group(db, group_id)

    unique_ids = list(set(payload.swimmer_ids))

    existing_ids = {
        id_ for (id_,) in db.execute(select(Swimmer.id).where(Swimmer.id.in_(unique_ids))).all()
    }
    for sid in unique_ids:
        if sid not in existing_ids:
            raise ServiceError(f"Neznámý plavec: id {sid}.", 422)

    db.execute(
        delete(SeasonGroupMember)
        .where(SeasonGroupMember.season_id == season_id, SeasonGroupMember.group_id == group_id)
        .execution_options(synchronize_session=False)
    )

    for swimmer_id in unique_ids:
        db.add(
            SeasonGroupMember(
                season_id=season_id,
                group_id=group_id,
                swimmer_id=swimmer_id,
            )
        )

    db.commit()
    return _season_group_members(db, season_id, group_id)


def get_group_schedule(db: Session, season_id: int, group_id: int) -> list[ScheduleSlotOut]:
    _require_season(db, season_id)
    _require_group(db, group_id)
    return _group_schedule(db, season_id, group_id)


def put_group_schedule(
    db: Session, season_id: int, group_id: int, payload: ScheduleIn
) -> list[ScheduleSlotOut]:
    _require_season(db, season_id)
    _require_group(db, group_id)

    _validate_schedule_slots(payload)

    db.execute(
        delete(TrainingSchedule)
        .where(TrainingSchedule.season_id == season_id, TrainingSchedule.group_id == group_id)
        .execution_options(synchronize_session=False)
    )

    for slot in payload.slots:
        db.add(
            TrainingSchedule(
                season_id=season_id,
                group_id=group_id,
                weekday=slot.weekday,
                start_time=slot.start_time,
                end_time=slot.end_time,
            )
        )

    db.commit()
    return _group_schedule(db, season_id, group_id)


def get_group_coaches(db: Session, season_id: int, group_id: int) -> list[CoachOut]:
    _require_season(db, season_id)
    _require_group(db, group_id)
    return _group_coaches(db, season_id, group_id)


def put_group_coaches(
    db: Session, season_id: int, group_id: int, payload: CoachesIn
) -> list[CoachOut]:
    _require_season(db, season_id)
    _require_group(db, group_id)

    unique_user_ids = list(set(payload.user_ids))

    existing_coach_ids = {
        id_
        for (id_,) in db.execute(
            select(User.id).where(User.id.in_(unique_user_ids), User.role == UserRole.COACH.value)
        ).all()
    }
    for uid in unique_user_ids:
        if uid not in existing_coach_ids:
            raise ServiceError(f"Neznámý trenér: id {uid}.", 422)

    db.execute(
        delete(CoachGroup)
        .where(CoachGroup.season_id == season_id, CoachGroup.group_id == group_id)
        .execution_options(synchronize_session=False)
    )

    for user_id in unique_user_ids:
        db.add(
            CoachGroup(
                season_id=season_id,
                group_id=group_id,
                user_id=user_id,
            )
        )

    db.commit()
    return _group_coaches(db, season_id, group_id)
