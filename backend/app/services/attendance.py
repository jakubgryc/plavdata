from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    Attendance,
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
from app.schemas.attendance import (
    AttendanceEntry,
    ContextGroup,
    ContextOut,
    DayOut,
    ImportSource,
    SaveDayIn,
    ScheduleSlot,
    SwimmerBrief,
    TrainingOut,
    WeekDayOut,
    WeekOut,
)
from app.schemas.attendance_admin import SeasonOut
from app.services.attendance_admin import get_season_for_date
from app.services.errors import ServiceError

_PRAGUE = ZoneInfo("Europe/Prague")


def prague_today() -> date:
    return datetime.now(_PRAGUE).date()


def _check_group_access(db: Session, season_id: int, group_id: int, user: User) -> None:
    if user.role == UserRole.ADMIN:
        return
    row = db.scalars(
        select(CoachGroup).where(
            CoachGroup.season_id == season_id,
            CoachGroup.group_id == group_id,
            CoachGroup.user_id == user.id,
        )
    ).first()
    if not row:
        raise ServiceError("K této skupině nemáš přístup.", 403)


def _accessible_group_ids(db: Session, season_id: int, user: User) -> set[int]:
    if user.role == UserRole.ADMIN:
        return {
            gid
            for (gid,) in db.execute(
                select(TrainingSchedule.group_id)
                .where(TrainingSchedule.season_id == season_id)
                .distinct()
            ).all()
        }
    return {
        gid
        for (gid,) in db.execute(
            select(CoachGroup.group_id).where(
                CoachGroup.season_id == season_id, CoachGroup.user_id == user.id
            )
        ).all()
    }


def _get_group_swimmers(db: Session, season_id: int, group_id: int) -> list[Swimmer]:
    return db.scalars(
        select(Swimmer)
        .join(SeasonGroupMember, SeasonGroupMember.swimmer_id == Swimmer.id)
        .where(SeasonGroupMember.season_id == season_id, SeasonGroupMember.group_id == group_id)
        .order_by(Swimmer.surname, Swimmer.name)
    ).all()


def _build_training_out(db: Session, training: Training) -> TrainingOut:
    saved_by_user = db.scalars(select(User).where(User.id == training.saved_by)).first()
    attendance_rows = db.scalars(
        select(Attendance).where(Attendance.training_id == training.id)
    ).all()
    return TrainingOut(
        total_meters=training.total_meters,
        drill_meters=training.drill_meters,
        kick_meters=training.kick_meters,
        description=training.description,
        duration_minutes=training.duration_minutes,
        saved_by_name=saved_by_user.username if saved_by_user else "",
        saved_at=training.saved_at,
        attendance=[
            AttendanceEntry(swimmer_id=a.swimmer_id, present=a.present) for a in attendance_rows
        ],
    )


def _build_day_out(db: Session, day: date, season: Season | None, group_id: int) -> DayOut:
    if season is None:
        return DayOut(date=day, is_training_day=False, schedule=None, swimmers=[], training=None)

    sched = db.scalars(
        select(TrainingSchedule).where(
            TrainingSchedule.season_id == season.id,
            TrainingSchedule.group_id == group_id,
            TrainingSchedule.weekday == day.isoweekday(),
        )
    ).first()
    schedule_slot = (
        ScheduleSlot(weekday=sched.weekday, start_time=sched.start_time, end_time=sched.end_time)
        if sched
        else None
    )

    swimmers = _get_group_swimmers(db, season.id, group_id)
    swimmer_briefs = [SwimmerBrief(id=s.id, name=s.name, surname=s.surname) for s in swimmers]

    training = db.scalars(
        select(Training).where(Training.group_id == group_id, Training.date == day)
    ).first()
    training_out = _build_training_out(db, training) if training else None

    return DayOut(
        date=day,
        is_training_day=sched is not None,
        schedule=schedule_slot,
        swimmers=swimmer_briefs,
        training=training_out,
    )


def get_context(db: Session, user: User, day: date | None) -> ContextOut:
    """Current season and the groups visible to the user; season=None outside any season."""
    if day is None:
        day = prague_today()

    season = get_season_for_date(db, day)
    if season is None:
        return ContextOut(season=None, groups=[])

    group_ids = _accessible_group_ids(db, season.id, user)
    if not group_ids:
        return ContextOut(season=SeasonOut.model_validate(season), groups=[])

    groups = db.scalars(
        select(Group).where(Group.id.in_(group_ids)).order_by(Group.display_order)
    ).all()

    context_groups: list[ContextGroup] = []
    for g in groups:
        sched_rows = db.scalars(
            select(TrainingSchedule)
            .where(TrainingSchedule.season_id == season.id, TrainingSchedule.group_id == g.id)
            .order_by(TrainingSchedule.weekday)
        ).all()
        schedule = [
            ScheduleSlot(weekday=s.weekday, start_time=s.start_time, end_time=s.end_time)
            for s in sched_rows
        ]
        context_groups.append(
            ContextGroup(id=g.id, display_name_cs=g.display_name_cs, schedule=schedule)
        )

    return ContextOut(season=SeasonOut.model_validate(season), groups=context_groups)


def get_day(db: Session, user: User, group_id: int, day: date) -> DayOut:
    season = get_season_for_date(db, day)
    if season is None:
        raise ServiceError("Datum nespadá do žádné sezóny.", 404)

    _check_group_access(db, season.id, group_id, user)
    return _build_day_out(db, day, season, group_id)


def save_day(db: Session, user: User, payload: SaveDayIn) -> DayOut:
    season = get_season_for_date(db, payload.date)
    if season is None:
        raise ServiceError("Datum nespadá do žádné sezóny.", 404)

    _check_group_access(db, season.id, payload.group_id, user)

    if payload.duration_minutes is not None and not (1 <= payload.duration_minutes <= 600):
        raise ServiceError("Délka tréninku musí být mezi 1 a 600 minutami.", 422)

    existing_training = db.scalars(
        select(Training).where(Training.group_id == payload.group_id, Training.date == payload.date)
    ).first()
    if existing_training is None:
        sched = db.scalars(
            select(TrainingSchedule).where(
                TrainingSchedule.season_id == season.id,
                TrainingSchedule.group_id == payload.group_id,
                TrainingSchedule.weekday == payload.date.isoweekday(),
            )
        ).first()
        if sched is None:
            raise ServiceError("Tento den nemá skupina trénink dle rozvrhu.", 422)

    swimmer_ids = [entry.swimmer_id for entry in payload.attendance]

    seen: set[int] = set()
    for sid in swimmer_ids:
        if sid in seen:
            raise ServiceError(f"Duplicitní plavec: id {sid}.", 422)
        seen.add(sid)

    valid_ids = {
        sid
        for (sid,) in db.execute(
            select(SeasonGroupMember.swimmer_id).where(
                SeasonGroupMember.season_id == season.id,
                SeasonGroupMember.group_id == payload.group_id,
            )
        ).all()
    }
    for sid in swimmer_ids:
        if sid not in valid_ids:
            raise ServiceError(f"Plavec není členem skupiny v této sezóně: id {sid}.", 422)

    training = existing_training
    if training is None:
        training = Training(
            group_id=payload.group_id,
            season_id=season.id,
            date=payload.date,
            total_meters=payload.total_meters,
            drill_meters=payload.drill_meters,
            kick_meters=payload.kick_meters,
            description=payload.description,
            duration_minutes=payload.duration_minutes,
            saved_by=user.id,
            saved_at=datetime.now(UTC),
        )
        db.add(training)
    else:
        training.total_meters = payload.total_meters
        training.drill_meters = payload.drill_meters
        training.kick_meters = payload.kick_meters
        training.description = payload.description
        training.duration_minutes = payload.duration_minutes
        training.saved_by = user.id
        training.saved_at = datetime.now(UTC)

    db.flush()

    db.execute(
        delete(Attendance)
        .where(Attendance.training_id == training.id)
        .execution_options(synchronize_session=False)
    )
    for entry in payload.attendance:
        db.add(
            Attendance(
                training_id=training.id,
                swimmer_id=entry.swimmer_id,
                present=entry.present,
            )
        )

    db.commit()

    return _build_day_out(db, payload.date, season, payload.group_id)


def get_import_sources(
    db: Session, user: User, day: date, exclude_group_id: int
) -> list[ImportSource]:
    season = get_season_for_date(db, day)
    if season is None:
        return []

    accessible_group_ids = _accessible_group_ids(db, season.id, user)
    accessible_group_ids.discard(exclude_group_id)
    if not accessible_group_ids:
        return []

    training_group_ids = {
        gid
        for (gid,) in db.execute(
            select(Training.group_id).where(
                Training.date == day, Training.group_id.in_(accessible_group_ids)
            )
        ).all()
    }
    if not training_group_ids:
        return []

    groups = db.scalars(
        select(Group).where(Group.id.in_(training_group_ids)).order_by(Group.display_order)
    ).all()
    return [ImportSource(group_id=g.id, display_name_cs=g.display_name_cs) for g in groups]


def get_week(db: Session, user: User, group_id: int, week_start: date) -> WeekOut:
    if week_start.isoweekday() != 1:
        raise ServiceError("week_start musí být pondělí.", 422)

    primary_season = get_season_for_date(db, week_start)
    if primary_season is None:
        for i in range(1, 7):
            primary_season = get_season_for_date(db, week_start + timedelta(days=i))
            if primary_season is not None:
                break

    if primary_season is not None:
        _check_group_access(db, primary_season.id, group_id, user)
    elif user.role != UserRole.ADMIN:
        raise ServiceError("K této skupině nemáš přístup.", 403)

    checked_season_ids: set[int] = set()
    if primary_season is not None:
        checked_season_ids.add(primary_season.id)

    swimmers = (
        _get_group_swimmers(db, primary_season.id, group_id) if primary_season is not None else []
    )
    swimmer_briefs = [SwimmerBrief(id=s.id, name=s.name, surname=s.surname) for s in swimmers]

    days: list[WeekDayOut] = []
    for i in range(7):
        day = week_start + timedelta(days=i)
        day_season = get_season_for_date(db, day)

        if day_season is None:
            days.append(
                WeekDayOut(
                    date=day,
                    is_training_day=False,
                    schedule=None,
                    filled=False,
                    present_count=None,
                    saved_by_name=None,
                    saved_at=None,
                    attendance=[],
                )
            )
            continue

        if day_season.id not in checked_season_ids:
            _check_group_access(db, day_season.id, group_id, user)
            checked_season_ids.add(day_season.id)

        sched = db.scalars(
            select(TrainingSchedule).where(
                TrainingSchedule.season_id == day_season.id,
                TrainingSchedule.group_id == group_id,
                TrainingSchedule.weekday == day.isoweekday(),
            )
        ).first()
        schedule_slot = (
            ScheduleSlot(
                weekday=sched.weekday, start_time=sched.start_time, end_time=sched.end_time
            )
            if sched
            else None
        )

        training = db.scalars(
            select(Training).where(Training.group_id == group_id, Training.date == day)
        ).first()
        if training is not None:
            saved_by_user = db.scalars(select(User).where(User.id == training.saved_by)).first()
            attendance_rows = db.scalars(
                select(Attendance).where(Attendance.training_id == training.id)
            ).all()
            days.append(
                WeekDayOut(
                    date=day,
                    is_training_day=sched is not None,
                    schedule=schedule_slot,
                    filled=True,
                    present_count=sum(1 for a in attendance_rows if a.present),
                    saved_by_name=(saved_by_user.username if saved_by_user else ""),
                    saved_at=training.saved_at,
                    attendance=[
                        AttendanceEntry(swimmer_id=a.swimmer_id, present=a.present)
                        for a in attendance_rows
                    ],
                )
            )
        else:
            days.append(
                WeekDayOut(
                    date=day,
                    is_training_day=sched is not None,
                    schedule=schedule_slot,
                    filled=False,
                    present_count=None,
                    saved_by_name=None,
                    saved_at=None,
                    attendance=[],
                )
            )

    return WeekOut(swimmers=swimmer_briefs, days=days)
