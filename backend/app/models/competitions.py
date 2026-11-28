import datetime

from sqlalchemy import Column, ForeignKey, Integer, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

competition_tag_association = Table(
    "competition_tag_association",
    Base.metadata,
    Column("competition_id", Integer, ForeignKey("competitions.id"), primary_key=True),
    Column("tag_id", Integer, ForeignKey("competition_tags.id"), primary_key=True),
)


class CompetitionTag(Base):
    __tablename__ = "competition_tags"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    # competitionTagId from API
    csps_competition_tag_id: Mapped[int] = mapped_column(unique=True)
    title: Mapped[str]
    key: Mapped[str]

    competitions: Mapped[list["Competition"]] = relationship(
        secondary=competition_tag_association, back_populates="tags"
    )


class Competition(Base):
    __tablename__ = "competitions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    # competitionId from API
    csps_competition_id: Mapped[int] = mapped_column(unique=True)
    title: Mapped[str]
    description: Mapped[str | None]
    sport: Mapped[int | None]
    start_date: Mapped[datetime.date]
    end_date: Mapped[datetime.date]
    location: Mapped[str | None]
    location_region: Mapped[str | None]
    club_id: Mapped[int | None]
    # ACTIVE, etc.
    competition_state: Mapped[str | None]
    pool_length: Mapped[int | None]
    has_plan: Mapped[bool | None] = mapped_column(default=False)
    has_results: Mapped[bool | None] = mapped_column(default=False)
    plan_file_name: Mapped[str | None]
    results_file_name: Mapped[str | None]
    # MANUAL, SEMIMANUAL, etc.
    stopwatch_type: Mapped[str | None]
    elapsed: Mapped[bool | None] = mapped_column(default=False)
    irregular_pool: Mapped[bool | None] = mapped_column(default=False)
    masters: Mapped[bool | None] = mapped_column(default=False)

    tags: Mapped[list["CompetitionTag"]] = relationship(
        secondary=competition_tag_association, back_populates="competitions"
    )
