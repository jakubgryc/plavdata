from collections import defaultdict
from contextlib import suppress
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import and_, func, select
from sqlalchemy.orm import contains_eager

from app.constants import EXCLUDED_COMPETITION_LOCATIONS
from app.core.deps import DbSession
from app.models import Course, Discipline, Result, Swimmer
from app.schemas.common import CourseOut, DisciplineOut
from app.schemas.results import (
    ClubRecordOut,
    ComparisonRequest,
    PaginatedSwimmerResultRowOut,
    RecordHolderOut,
    RecordProgressionStepOut,
    ResultOut,
    SwimmerResultOut,
    SwimmerResultRowOut,
)
from app.schemas.swimmers import SwimmerOut
from app.services.results import (
    get_club_records,
    get_record_holders,
    get_record_progression,
)

router = APIRouter(
    prefix="/results",
    tags=["results"],
)


@router.post(
    "/compare",
    summary="Get results for given swimmers grouped by swimmer",
    response_model=list[SwimmerResultOut],
)
def get_results(
    request: ComparisonRequest,
    db: DbSession,
):
    """
    Returns a list of objects, one per swimmer_id:
    [
      { "swimmer": {..}, "results": [ {...}, ... ] },
      ...
    ]
    """

    swimmer_ids = request.swimmer_ids
    discipline_code = request.discipline_code
    course = request.course

    query = db.scalars(
        select(Result)
        .join(Result.swimmer)
        .join(Result.discipline)
        .join(Result.course)
        .where(Swimmer.id.in_(swimmer_ids))
        .where(Discipline.code == discipline_code)
        .where(Course.length == course)
        .options(
            contains_eager(Result.swimmer).joinedload(Swimmer.group_rel),
            contains_eager(Result.discipline),
            contains_eager(Result.course),
        )
        .order_by(Swimmer.surname.asc(), Result.date.asc())
    ).all()

    # Group results by swimmer while preserving order of appearance from the query
    grouped = defaultdict(list)
    for r in query:
        sid = r.swimmer.id
        if sid not in grouped:
            grouped[sid] = {"swimmer": r.swimmer, "results": []}
        grouped[sid]["results"].append(r)

    swimmer_results: list[SwimmerResultOut] = []
    for data in grouped.values():
        swimmer_model = data["swimmer"]

        swimmer_out = SwimmerOut.with_age(swimmer_model)

        results_out: list[ResultOut] = []
        for r in data["results"]:
            # Rename freestyle discipline to VZ
            discipline_out = DisciplineOut.rename_freestyle(r.discipline)

            course_out = CourseOut(type=r.course.type, length=r.course.length)

            date_dt = r.date

            comparison = r.comparison_to_best

            result_out = ResultOut(
                discipline=discipline_out,
                course=course_out,
                time=r.time,
                comparison_to_best=comparison,
                split_time=r.split_time,
                relay_part=r.relay_part,
                improvement=r.improvement,
                competition_location=r.competition_location,
                date=date_dt,
            )
            results_out.append(result_out)

        swimmer_results.append(SwimmerResultOut(swimmer=swimmer_out, results=results_out))
    return swimmer_results


@router.get(
    "/record-progression",
    summary="Get historical progression of a club record",
    response_model=list[RecordProgressionStepOut],
)
def get_record_progression_endpoint(
    db: DbSession,
    discipline_code: Annotated[str, Query(description="e.g. '100 VZ'")],
    sex: Annotated[str, Query(description="'male' or 'female'")],
    course: Annotated[int, Query(description="Pool length in meters, 25 or 50")] = 25,
    age_category: Annotated[
        str, Query(description="Age category code, e.g. '12' or 'open'")
    ] = "open",
):
    """
    Returns the chronological progression of the club record for the given
    discipline, course, sex, and age category. Each step is a result that
    was strictly faster than every eligible result before it. Computed on
    the fly from the results table — nothing is stored.
    """
    steps = get_record_progression(db, discipline_code, course, sex, age_category)
    if steps is None:
        raise HTTPException(status_code=404, detail="Věková kategorie nenalezena.")

    return [
        RecordProgressionStepOut(
            result_id=step["result"].id,
            swimmer_id=step["swimmer"].id,
            name=step["swimmer"].name,
            surname=step["swimmer"].surname,
            time=step["result"].time,
            previous_time=step["previous_best"],
            age_at_result=step["result"].age_at_result,
            split_time=step["result"].split_time,
            relay_part=step["result"].relay_part,
            competition_location=step["result"].competition_location,
            date=step["result"].date,
        )
        for step in steps
    ]


@router.get(
    "/club-records",
    summary="Get all club records for a given course",
    response_model=list[ClubRecordOut],
)
def get_all_club_records(
    db: DbSession,
    course: int = 25,
):
    """
    Returns all club records for the given course length.
    """
    records = get_club_records(db, course)

    club_records_out = [
        ClubRecordOut(
            discipline_code=r.discipline_code,
            age_category=r.age_category,
            swimmer_id=r.swimmer_id,
            name=r.name,
            surname=r.surname,
            birth_year=r.birth_year,
            sex=r.sex,
            time=r.time,
            age_at_result=r.age_at_result,
            split_time=r.split_time,
            relay_part=r.relay_part,
            competition_location=r.competition_location,
            date=r.date,
        )
        for r in records
    ]

    return club_records_out


@router.get(
    "/record-holders",
    summary="Rank swimmers by number of club records held",
    response_model=list[RecordHolderOut],
)
def get_all_record_holders(db: DbSession):
    """
    Returns swimmers ranked by how many club records they currently hold
    in total (across both course lengths), most records first, including
    the per-course breakdown (25m / 50m).
    """
    holders = get_record_holders(db)

    return [
        RecordHolderOut(
            swimmer_id=row.swimmer_id,
            name=row.name,
            surname=row.surname,
            sex=row.sex,
            record_count=row.record_count,
            record_count_25=row.record_count_25,
            record_count_50=row.record_count_50,
        )
        for row in holders
    ]


@router.get("/statistics", summary="Get results", response_model=PaginatedSwimmerResultRowOut)
def get_statistics(
    db: DbSession,
    discipline_code: Annotated[str, Query()],
    gender: Annotated[str, Query()],
    course: Annotated[
        str | None, Query(description="Pool length in meters, e.g. '25' or '50'")
    ] = None,
    age_category: Annotated[str, Query()] = "open",
    time_type: Annotated[str, Query()] = "onlyFinal",
    view_mode: Annotated[str, Query()] = "best",
    date_from: Annotated[str | None, Query()] = None,
    date_to: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_limit: Annotated[int, Query(ge=1, le=100)] = 25,
):
    query = (
        select(
            Result.id.label("result_id"),
            Swimmer.id.label("swimmer_id"),
            Swimmer.name.label("swimmer_name"),
            Swimmer.surname.label("swimmer_surname"),
            Swimmer.birth_year.label("birth_year"),
            Result.time.label("time"),
            Result.points.label("points"),
            Result.split_time.label("split_time"),
            Result.relay_part.label("relay_part"),
            Course.length.label("pool_length"),
            Result.competition_location.label("location"),
            Result.date.label("date"),
        )
        .join(Swimmer, Result.swimmer_id == Swimmer.id)
        .join(Discipline, Result.discipline_id == Discipline.id)
        .join(Course, Result.course_id == Course.id)
    )

    filters = [Discipline.code == discipline_code]

    filters.append(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))

    filters.append(Swimmer.sex == gender)

    if course:
        with suppress(ValueError):
            filters.append(Course.length == int(course))

    if time_type == "onlyFinal":
        filters.append(Result.split_time.is_(False))
        filters.append(Result.relay_part.is_(False))

    if date_from:
        filters.append(Result.date >= datetime.fromisoformat(date_from).date())
    if date_to:
        filters.append(Result.date <= datetime.fromisoformat(date_to).date())

    if age_category != "open":
        if age_category == "junior":
            filters.append(Result.age_at_result <= 18)
            filters.append(Result.age_at_result >= 15)
        else:
            age = int(age_category)
            filters.append(Result.age_at_result == age)

    query = query.filter(and_(*filters))

    if view_mode == "best":
        ranked = query.add_columns(
            func.row_number().over(partition_by=Swimmer.id, order_by=Result.time).label("rn")
        ).subquery()
        query = select(ranked).where(ranked.c.rn == 1).order_by(ranked.c.time, ranked.c.date)
        total = db.scalar(select(func.count()).select_from(query.subquery()))
    else:
        total = db.scalar(select(func.count()).select_from(query.subquery()))
        query = query.order_by(Result.time, Result.date)

    offset = (page - 1) * page_limit
    rows = db.execute(query.offset(offset).limit(page_limit)).all()
    rows_out = [
        SwimmerResultRowOut(
            result_id=row.result_id,
            swimmer_id=row.swimmer_id,
            swimmer_name=row.swimmer_name,
            swimmer_surname=row.swimmer_surname,
            split_time=row.split_time,
            relay_part=row.relay_part,
            birth_year=row.birth_year,
            time=row.time,
            points=row.points,
            pool_length=row.pool_length,
            location=row.location,
            date=row.date,
        )
        for row in rows
    ]
    return PaginatedSwimmerResultRowOut(
        total=total,
        page=page,
        page_limit=page_limit,
        results=rows_out,
    )
