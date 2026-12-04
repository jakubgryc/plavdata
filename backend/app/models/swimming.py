import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

if TYPE_CHECKING:
    from app.models.competitions import Competition

EPOCH = datetime.datetime(1970, 1, 1)


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    type: Mapped[str]
    length: Mapped[int]


class Discipline(Base):
    __tablename__ = "disciplines"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str]
    code: Mapped[str]


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(unique=True)
    display_name_cs: Mapped[str]
    # Manual ordering of groups in public views (lower = first); managed
    # via drag & drop in the admin center.
    display_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    # ID of the corresponding group in the ČSPS Yarmill system (manual mapping,
    # set in the admin group detail). NULL = group is not synced to Yarmill.
    yarmill_group_id: Mapped[int | None]
    # Morning groups gather swimmers from multiple home groups for morning
    # trainings. Yarmill sync writes their plan per swimmer (userId set,
    # userGroupId null) instead of group-wide, and skips the GroupToUsers copy.
    is_morning_group: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    swimmers: Mapped[list[Swimmer]] = relationship(back_populates="group_rel")


class Swimmer(Base):
    __tablename__ = "swimmers"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    csps_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    name: Mapped[str]
    surname: Mapped[str]
    birth_year: Mapped[int]
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id"))
    sex: Mapped[str | None]
    membership_start: Mapped[datetime.date | None]
    membership_end: Mapped[datetime.date | None]
    show_in_comparison: Mapped[bool | None] = mapped_column(default=False)
    show_in_personal_bests: Mapped[bool | None] = mapped_column(default=False)
    show_in_relay_builder: Mapped[bool | None] = mapped_column(default=False)
    # ID of the corresponding user in the ČSPS Yarmill system (manual mapping,
    # set in the admin swimmer center). NULL = swimmer is not synced to Yarmill.
    yarmill_user_id: Mapped[int | None]

    group_rel: Mapped[Group | None] = relationship(back_populates="swimmers")
    personal_bests: Mapped[list[PersonalBest]] = relationship(
        back_populates="swimmer", cascade="all, delete-orphan"
    )
    results: Mapped[list[Result]] = relationship(
        back_populates="swimmer", cascade="all, delete-orphan"
    )

    @property
    def group_display_name(self) -> str | None:
        """Czech display name of the swimmer's group, or None when ungrouped."""
        return self.group_rel.display_name_cs if self.group_rel else None


class Result(Base):
    __tablename__ = "results"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    swimmer_id: Mapped[int | None] = mapped_column(ForeignKey("swimmers.id"))
    discipline_id: Mapped[int | None] = mapped_column(ForeignKey("disciplines.id"))
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"))
    competition_id: Mapped[int | None] = mapped_column(ForeignKey("competitions.id"))
    csps_result_id: Mapped[str | None]
    time: Mapped[int]
    comparison_to_best: Mapped[int | None]
    split_time: Mapped[bool | None]
    relay_part: Mapped[bool | None]
    improvement: Mapped[bool | None]
    competition_location: Mapped[str | None]  # nullable just in case
    date: Mapped[datetime.date]
    points: Mapped[int | None]
    age_at_result: Mapped[int | None]

    discipline: Mapped[Discipline | None] = relationship()
    course: Mapped[Course | None] = relationship()
    swimmer: Mapped[Swimmer | None] = relationship(back_populates="results")
    club_record: Mapped[list[ClubRecord]] = relationship(
        back_populates="result",
        cascade="all, delete-orphan",
    )
    competition: Mapped[Competition | None] = relationship()

    __table_args__ = (
        Index("idx_swimmer_pb_lookup", "swimmer_id", "discipline_id", "course_id", "time"),
        Index("idx_result_competition_id", "competition_id"),
    )


class PersonalBest(Base):
    __tablename__ = "personal_bests"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    swimmer_id: Mapped[int | None] = mapped_column(ForeignKey("swimmers.id"))
    discipline_id: Mapped[int | None] = mapped_column(ForeignKey("disciplines.id"))
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"))
    time: Mapped[int]
    split_time: Mapped[bool | None]
    relay_part: Mapped[bool | None]
    points: Mapped[int | None]
    competition_location: Mapped[str | None]
    date: Mapped[datetime.date]

    discipline: Mapped[Discipline | None] = relationship()
    course: Mapped[Course | None] = relationship()
    swimmer: Mapped[Swimmer | None] = relationship(back_populates="personal_bests")


class AgeCategory(Base):
    __tablename__ = "age_categories"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(20))
    min_age: Mapped[int | None]
    max_age: Mapped[int]


class ClubRecord(Base):
    __tablename__ = "club_records"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("results.id"))
    age_category_id: Mapped[int] = mapped_column(ForeignKey("age_categories.id"))

    __table_args__ = (
        UniqueConstraint("result_id", "age_category_id", name="uix_result_age_category"),
    )

    result: Mapped[Result] = relationship(back_populates="club_record")
    age_category: Mapped[AgeCategory] = relationship()


class ApiSync(Base):
    __tablename__ = "api_syncs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    personal_bests_last_fetch: Mapped[datetime.datetime] = mapped_column(default=EPOCH)
    results_last_fetch: Mapped[datetime.datetime] = mapped_column(default=EPOCH)
