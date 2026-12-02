from collections import defaultdict
from datetime import date

from sqlalchemy import Integer, case, extract, func, select
from sqlalchemy.orm import Session

from app.constants import DNF_THRESHOLD, EXCLUDED_COMPETITION_LOCATIONS
from app.domain.disciplines import to_display_code
from app.models import (
    AgeCategory,
    ClubRecord,
    Competition,
    Course,
    Discipline,
    PersonalBest,
    Result,
    Swimmer,
)
from app.schemas.profile import (
    CompetitionDetail,
    CompetitionResultDetailOut,
    PersonalBestDetail,
    PersonalBestsByCourse,
    QuarterlyImprovement,
    RecordChanceOut,
    StartsByStroke,
    StartsByYear,
    SwimmerClubRecord,
    SwimmerStats,
    TopResult,
)
from app.schemas.swimmers import SwimmerBasicInfo
from app.services.common import build_result_entry, fetch_club_record_ids


def get_swimmer_basic_info(db: Session, swimmer_id: int) -> SwimmerBasicInfo | None:
    swimmer = db.scalars(select(Swimmer).where(Swimmer.id == swimmer_id)).first()
    if not swimmer:
        return None

    return SwimmerBasicInfo(
        id=swimmer.id,
        csps_id=swimmer.csps_id,
        name=swimmer.name,
        surname=swimmer.surname,
        birth_year=swimmer.birth_year,
        group=swimmer.group_display_name,
        sex=swimmer.sex,
    )


def get_swimmer_stats(db: Session, swimmer_id: int) -> SwimmerStats:
    """Get swimmer statistics (starts, competitions, PBs, club records)."""
    current_year = date.today().year

    total_starts = (
        db.scalar(
            select(func.count(Result.id))
            .where(Result.swimmer_id == swimmer_id)
            .where(Result.split_time.is_(False))
            .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        )
        or 0
    )

    year_starts = (
        db.scalar(
            select(func.count(Result.id))
            .where(Result.swimmer_id == swimmer_id)
            .where(extract("year", Result.date) == current_year)
            .where(Result.split_time.is_(False))
            .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        )
        or 0
    )

    total_competitions = (
        db.scalar(
            select(func.count(func.distinct(Result.competition_id)))
            .where(Result.swimmer_id == swimmer_id)
            .where(Result.competition_id.isnot(None))
            .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        )
        or 0
    )

    year_competitions = (
        db.scalar(
            select(func.count(func.distinct(Result.competition_id)))
            .where(Result.swimmer_id == swimmer_id)
            .where(extract("year", Result.date) == current_year)
            .where(Result.competition_id.isnot(None))
            .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        )
        or 0
    )

    year_pbs = (
        db.scalar(
            select(func.count(Result.id))
            .where(Result.swimmer_id == swimmer_id)
            .where(extract("year", Result.date) == current_year)
            .where(Result.improvement.is_(True))
            .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        )
        or 0
    )

    club_records_count = (
        db.scalar(
            select(func.count(ClubRecord.id))
            .join(Result, ClubRecord.result_id == Result.id)
            .where(Result.swimmer_id == swimmer_id)
            .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        )
        or 0
    )

    return SwimmerStats(
        total_starts=total_starts,
        year_starts=year_starts,
        total_competitions=total_competitions,
        year_competitions=year_competitions,
        year_personal_bests=year_pbs,
        club_records=club_records_count,
    )


def get_swimmer_top_results(db: Session, swimmer_id: int, limit: int = 3) -> list[TopResult]:
    """Get swimmer's top results by FINA points (unique disciplines only)."""

    ranked_subquery = (
        select(
            Discipline.title.label("discipline"),
            Result.time,
            Result.points,
            Result.date,
            func.row_number()
            .over(partition_by=Discipline.id, order_by=Result.points.desc())
            .label("rank"),
        )
        .join(Discipline, Result.discipline_id == Discipline.id)
        .where(
            Result.swimmer_id == swimmer_id,
            Result.points.isnot(None),
            Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS),
        )
    ).subquery()

    query = (
        select(ranked_subquery)
        .where(ranked_subquery.c.rank == 1)
        .order_by(ranked_subquery.c.points.desc())
        .limit(limit)
    )

    rows = db.execute(query).all()

    return [
        TopResult(
            discipline=row.discipline,
            time=row.time,
            points=row.points,
            date=row.date.isoformat() if row.date else None,
        )
        for row in rows
    ]


def get_swimmer_starts_by_year(db: Session, swimmer_id: int) -> list[StartsByYear]:
    """Get number of starts per year for the swimmer."""
    results = db.execute(
        select(extract("year", Result.date).label("year"), func.count(Result.id).label("starts"))
        .where(Result.swimmer_id == swimmer_id)
        .where(Result.split_time.is_(False))
        .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        .group_by(extract("year", Result.date))
        .order_by(extract("year", Result.date))
    ).all()

    return [StartsByYear(year=int(row.year), starts=row.starts) for row in results]


def get_swimmer_competitions(db: Session, swimmer_id: int) -> list[CompetitionDetail]:
    """Get detailed information about competitions the swimmer attended with individual results."""
    results_data = db.execute(
        select(
            Competition.title.label("comp_name"),
            Competition.start_date,
            Competition.location,
            Competition.pool_length,
            Discipline.title.label("discipline"),
            Discipline.code.label("discipline_code"),
            Result.id.label("result_id"),
            Result.time,
            Result.improvement,
            Result.comparison_to_best,
            Result.relay_part,
            Result.points,
            Result.competition_id,
        )
        .join(Competition, Result.competition_id == Competition.id)
        .join(Discipline, Result.discipline_id == Discipline.id)
        .where(Result.swimmer_id == swimmer_id)
        .where(Result.split_time.is_(False))
        .where(Result.competition_id.isnot(None))
        .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        .order_by(Competition.start_date.desc())
    ).all()

    club_record_ids = fetch_club_record_ids(db, [row.result_id for row in results_data])

    # Group results by competition
    competitions_dict = {}
    for row in results_data:
        comp_id = row.competition_id
        if comp_id not in competitions_dict:
            competitions_dict[comp_id] = {
                "competitionId": comp_id,
                "name": row.comp_name,
                "date": row.start_date.isoformat() if row.start_date else None,
                "location": row.location,
                "poolLength": row.pool_length,
                "results": [],
            }

        competitions_dict[comp_id]["results"].append(build_result_entry(row, club_record_ids))

    return [
        CompetitionDetail(
            competition_id=comp["competitionId"],
            name=comp["name"],
            date=comp["date"],
            location=comp["location"],
            pool_length=comp["poolLength"],
            results=[CompetitionResultDetailOut(**entry) for entry in comp["results"]],
        )
        for comp in competitions_dict.values()
    ]


def get_swimmer_personal_bests(db: Session, swimmer_id: int) -> PersonalBestsByCourse:
    """Get swimmer's personal bests grouped by course length (25m and 50m)."""

    def get_pbs_for_course(course_id: int):
        return db.execute(
            select(
                Discipline.title.label("discipline"),
                Discipline.code.label("code"),
                PersonalBest.time,
                PersonalBest.points,
                PersonalBest.date,
                PersonalBest.competition_location,
                PersonalBest.split_time,
                PersonalBest.relay_part,
            )
            .join(Discipline, PersonalBest.discipline_id == Discipline.id)
            .where(PersonalBest.swimmer_id == swimmer_id)
            .where(PersonalBest.course_id == course_id)
        ).all()

    pbs_25m = get_pbs_for_course(1)  # 25m course
    pbs_50m = get_pbs_for_course(2)  # 50m course

    def format_pbs(pbs):
        return [
            PersonalBestDetail(
                discipline=row.discipline,
                code=row.code,
                time=row.time,
                split_time=row.split_time,
                relay_part=row.relay_part,
                points=row.points,
                date=row.date.isoformat() if row.date else None,
                location=row.competition_location,
            )
            for row in pbs
        ]

    return PersonalBestsByCourse(pb25m=format_pbs(pbs_25m), pb50m=format_pbs(pbs_50m))


def get_swimmer_starts_by_stroke(db: Session, swimmer_id: int) -> StartsByStroke:
    """Get total number of starts by stroke type for a swimmer."""
    results = db.execute(
        select(Discipline.code, func.count(Result.id).label("starts"))
        .join(Discipline, Result.discipline_id == Discipline.id)
        .where(Result.swimmer_id == swimmer_id)
        .where(Result.split_time.is_(False))
        .where(Result.relay_part.is_(False))
        .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        .group_by(Discipline.code)
    ).all()

    stroke_counts = defaultdict(int)

    for row in results:
        code = row.code.upper().split()[1]
        stroke_counts[code] += row.starts

    return StartsByStroke(
        Z=stroke_counts.get("Z", 0),
        P=stroke_counts.get("P", 0),
        M=stroke_counts.get("M", 0),
        K=stroke_counts.get("K", 0),
        O=stroke_counts.get("O", 0),
    )


def get_swimmer_quarterly_improvements(db: Session, swimmer_id: int) -> list[QuarterlyImprovement]:
    """Get quarterly improvement statistics for a swimmer."""

    quarter_expr = func.extract("quarter", Result.date)
    year_expr = func.extract("year", Result.date)

    results = db.execute(
        select(
            year_expr.label("year"),
            func.cast(quarter_expr, Integer).label("quarter"),
            func.count(Result.id).label("total_starts"),
            func.sum(case((Result.improvement.is_(True), 1), else_=0)).label("improvements"),
        )
        .where(Result.swimmer_id == swimmer_id)
        .where(Result.split_time.is_(False))
        .where(Result.relay_part.is_(False))
        .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        .group_by(year_expr, quarter_expr)
        .order_by(year_expr, quarter_expr)
    ).all()

    quarterly_data = []
    for row in results:
        improvements = row.improvements or 0
        total_starts = row.total_starts or 0
        improvement_rate = (
            round((improvements / total_starts * 100), 2) if total_starts > 0 else 0.0
        )

        quarterly_data.append(
            QuarterlyImprovement(
                quarter=f"Q{int(row.quarter)} {int(row.year)}",
                year=int(row.year),
                quarter_num=int(row.quarter),
                total_starts=total_starts,
                improvements=improvements,
                improvement_rate=improvement_rate,
            )
        )

    return quarterly_data


def get_swimmer_club_records(db: Session, swimmer_id: int) -> list[SwimmerClubRecord]:
    """
    Get all club records currently held by the swimmer, grouped per result:
    one swim standing as the record in several age categories is a single
    entry carrying all its categories (same shape as the home page's
    recent club records).
    """
    rows = db.execute(
        select(
            Result.id.label("result_id"),
            Course.length.label("course_length"),
            Discipline.code.label("discipline_code"),
            AgeCategory.code.label("age_category"),
            Result.time,
            Result.date,
            Result.competition_location,
            Result.split_time,
            Result.relay_part,
        )
        .select_from(ClubRecord)
        .join(ClubRecord.result)
        .join(ClubRecord.age_category)
        .join(Result.discipline)
        .join(Result.course)
        .where(Result.swimmer_id == swimmer_id)
        .where(Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS))
        .order_by(AgeCategory.max_age)
    ).all()

    grouped = {}
    for row in rows:
        entry = grouped.get(row.result_id)
        if entry is None:
            entry = {
                "resultId": row.result_id,
                "courseLength": row.course_length,
                # display codes use VZ for freestyle, the DB stores K
                "disciplineCode": to_display_code(row.discipline_code),
                "ageCategories": [],
                "time": row.time,
                "date": row.date,
                "competitionLocation": row.competition_location,
                "splitTime": row.split_time,
                "relayPart": row.relay_part,
            }
            grouped[row.result_id] = entry
        # ordered by max_age, so categories end up youngest -> oldest
        entry["ageCategories"].append(row.age_category)

    return [
        SwimmerClubRecord(
            result_id=entry["resultId"],
            course_length=entry["courseLength"],
            discipline_code=entry["disciplineCode"],
            age_categories=entry["ageCategories"],
            time=entry["time"],
            date=entry["date"],
            competition_location=entry["competitionLocation"],
            split_time=entry["splitTime"],
            relay_part=entry["relayPart"],
        )
        for entry in grouped.values()
    ]


def get_swimmer_record_chances(db: Session, swimmer_id: int) -> list[RecordChanceOut] | None:
    """
    For every club record, compare the swimmer's personal best (same
    discipline + course) with the record time and report the gap.

    - `pbTime`: the swimmer's best time that is ELIGIBLE for that record's
      age category — i.e. swum at age <= the category's max_age. For the
      12letí category of a 14-year-old this is their best time from when
      they were 12 or younger, not their current overall PB. For beatable
      categories it naturally equals the current PB (all their times are
      within the age limit).
    - `beatable`: whether the swimmer can still set a record in that age
      category (their current age must be <= the category's max_age —
      a 12-year-old can no longer break the 11-and-under records).
    - `holdsRecord`: whether the swimmer is the current holder.
    - `gap`: pbTime - record time in ms (positive = still missing this
      much; a record is only broken by a strictly faster time).
    - Entries where the swimmer has no eligible time carry pbTime/gap =
      None; the frontend skips them.

    Returns None if the swimmer does not exist.
    """
    swimmer = db.scalars(select(Swimmer).where(Swimmer.id == swimmer_id)).first()
    if not swimmer:
        return None

    current_year = date.today().year
    swimmer_age = current_year - swimmer.birth_year if swimmer.birth_year else None

    record_rows = db.execute(
        select(
            Course.length.label("course_length"),
            Discipline.id.label("discipline_id"),
            Discipline.code.label("discipline_code"),
            AgeCategory.code.label("age_category"),
            AgeCategory.max_age.label("max_age"),
            Result.time.label("record_time"),
            Result.swimmer_id.label("holder_id"),
            Swimmer.name.label("holder_name"),
            Swimmer.surname.label("holder_surname"),
        )
        .select_from(ClubRecord)
        .join(ClubRecord.result)
        .join(ClubRecord.age_category)
        .join(Result.discipline)
        .join(Result.course)
        .join(Result.swimmer)
        .where(Swimmer.sex == swimmer.sex)
    ).all()

    # Swimmer's times per (discipline, course) with the age at each result —
    # a category record can only be attacked with a time swum at an age
    # within that category's limit (same filters as record eligibility)
    result_rows = db.execute(
        select(
            Result.discipline_id.label("discipline_id"),
            Course.length.label("course_length"),
            Result.time.label("time"),
            Result.age_at_result.label("age_at_result"),
        )
        .join(Result.course)
        .where(
            Result.swimmer_id == swimmer_id,
            Result.time < DNF_THRESHOLD,
            Result.competition_location.notin_(EXCLUDED_COMPETITION_LOCATIONS),
            Result.age_at_result.isnot(None),
        )
    ).all()

    times_by_key: dict = {}
    for row in result_rows:
        times_by_key.setdefault((row.discipline_id, row.course_length), []).append(
            (row.age_at_result, row.time)
        )

    chances = []
    for row in record_rows:
        candidates = times_by_key.get((row.discipline_id, row.course_length), [])
        eligible_times = [time for age, time in candidates if age <= row.max_age]
        pb_time = min(eligible_times) if eligible_times else None
        beatable = swimmer_age is not None and row.max_age >= swimmer_age
        gap = pb_time - row.record_time if pb_time is not None else None
        chances.append(
            RecordChanceOut(
                course_length=row.course_length,
                discipline_code=to_display_code(row.discipline_code),
                age_category=row.age_category,
                max_age=row.max_age,
                record_time=row.record_time,
                holder_id=row.holder_id,
                holder_name=row.holder_name,
                holder_surname=row.holder_surname,
                beatable=beatable,
                holds_record=row.holder_id == swimmer_id,
                pb_time=pb_time,
                gap=gap,
            )
        )
    return chances
