import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Season(Base):
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(unique=True)
    start_date: Mapped[datetime.date]
    end_date: Mapped[datetime.date]


class SeasonGroupMember(Base):
    __tablename__ = "season_group_members"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="CASCADE"))
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    swimmer_id: Mapped[int] = mapped_column(ForeignKey("swimmers.id", ondelete="CASCADE"))

    __table_args__ = (
        UniqueConstraint("season_id", "group_id", "swimmer_id", name="uix_season_group_swimmer"),
        Index("idx_season_group_members_group_season", "group_id", "season_id"),
    )


class TrainingSchedule(Base):
    __tablename__ = "training_schedules"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="CASCADE"))
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    weekday: Mapped[int]
    start_time: Mapped[str] = mapped_column(String(5))
    end_time: Mapped[str] = mapped_column(String(5))

    __table_args__ = (
        UniqueConstraint("season_id", "group_id", "weekday", name="uix_season_group_weekday"),
        Index("idx_training_schedules_season_group", "season_id", "group_id"),
    )


class CoachGroup(Base):
    __tablename__ = "coach_groups"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id", ondelete="CASCADE"))
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))

    __table_args__ = (
        UniqueConstraint("season_id", "group_id", "user_id", name="uix_season_group_user"),
    )


class Training(Base):
    __tablename__ = "trainings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id"))
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"))
    date: Mapped[datetime.date]
    total_meters: Mapped[int | None]
    drill_meters: Mapped[int | None]
    kick_meters: Mapped[int | None]
    description: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int | None]
    saved_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    saved_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("group_id", "date", name="uix_training_group_date"),)


class Attendance(Base):
    __tablename__ = "attendances"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    training_id: Mapped[int] = mapped_column(ForeignKey("trainings.id", ondelete="CASCADE"))
    swimmer_id: Mapped[int] = mapped_column(ForeignKey("swimmers.id"))
    present: Mapped[bool]

    __table_args__ = (UniqueConstraint("training_id", "swimmer_id", name="uix_training_swimmer"),)
