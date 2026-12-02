from datetime import datetime

from app.schemas.base import ApiModel
from app.schemas.common import CourseOut, DisciplineOut
from app.schemas.swimmers import SwimmerOut


class PersonalBestOut(ApiModel):
    swimmer: SwimmerOut
    discipline: DisciplineOut
    course: CourseOut
    age_at_pb: int | None = None
    time: int
    points: int | None = None
    split_time: bool | None = None
    relay_part: bool | None = None
    competition_location: str | None = None
    date: datetime

    @classmethod
    def with_ages(cls, personal_best):
        swimmer = personal_best.swimmer
        discipline = personal_best.discipline
        date_at_pb = personal_best.date.year
        age_at_pb = date_at_pb - swimmer.birth_year if swimmer.birth_year else None

        return cls(
            swimmer=SwimmerOut.with_age(swimmer),
            discipline=DisciplineOut.rename_freestyle(discipline),
            course=CourseOut(type=personal_best.course.type, length=personal_best.course.length),
            age_at_pb=age_at_pb,
            time=personal_best.time,
            split_time=personal_best.split_time,
            relay_part=personal_best.relay_part,
            competition_location=personal_best.competition_location,
            date=personal_best.date,
            points=personal_best.points,
        )


class PersonalBestStrippedOut(ApiModel):
    discipline: DisciplineOut
    course: CourseOut
    age_at_pb: int | None = None
    time: int
    points: int | None = None
    split_time: bool | None = None
    relay_part: bool | None = None
    competition_location: str | None = None
    date: datetime


class SwimmerPersonalBestOut(ApiModel):
    swimmer: SwimmerOut
    personal_bests: list[PersonalBestStrippedOut]


class PBGroupOut(ApiModel):
    id: int
    display_name_cs: str


class PersonalBestFilter(ApiModel):
    swimmer_ids: list[int] | None = None
    discipline_ids: list[int] | None = None
    course: int | None = 25
