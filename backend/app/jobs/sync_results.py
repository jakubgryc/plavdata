import argparse
import asyncio
import logging
from collections import defaultdict
from collections.abc import Iterator, Sequence
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants import DEFAULT_AFTER_DATE, GENDERS
from app.db import Base, SessionLocal, engine
from app.integrations.csps import client
from app.integrations.csps.profile import get_swimmer_profile, parse_swimmer_data
from app.integrations.csps.schemas import CspsResult
from app.jobs.utils import wait_random
from app.models import Course, Discipline, Result, Swimmer
from app.core.logging import configure_cli_logging

logger = logging.getLogger(__name__)

PER_PAGE = 100


def _parse_date(value: str | None) -> date | None:
    return datetime.fromisoformat(value).date() if value else None


def _create_swimmer(db: Session, csps_id: int) -> Swimmer:
    swimmer_data = parse_swimmer_data(None, get_swimmer_profile(csps_id))
    logger.info("Adding new swimmer: %s %s", swimmer_data.name, swimmer_data.surname)
    swimmer = Swimmer(
        csps_id=swimmer_data.csps_id,
        name=swimmer_data.name,
        surname=swimmer_data.surname,
        birth_year=swimmer_data.birth_year,
        group_id=None,
        sex=swimmer_data.sex,
        membership_start=_parse_date(swimmer_data.membership_start),
        membership_end=_parse_date(swimmer_data.membership_end),
        show_in_comparison=False,
        show_in_personal_bests=False,
        show_in_relay_builder=False,
    )
    db.add(swimmer)
    db.commit()
    return swimmer


def _existing_result_keys(db: Session, swimmer_ids: set[int]) -> set[tuple]:
    rows = db.execute(
        select(
            Result.swimmer_id,
            Result.time,
            Result.discipline_id,
            Result.course_id,
            Result.competition_location,
            Result.csps_result_id,
            Result.split_time,
            Result.relay_part,
            Result.date,
            Result.points,
        ).where(Result.swimmer_id.in_(list(swimmer_ids)))
    ).all()
    return {tuple(row) for row in rows}


def save_results(
    db: Session,
    results: Sequence[CspsResult],
    disciplines: dict[str, Discipline],
    courses: dict[int, Course],
) -> int:
    swimmers = {swimmer.csps_id: swimmer for swimmer in db.scalars(select(Swimmer))}

    pending = []
    for entry in results:
        discipline = disciplines.get(entry.discipline_name)
        course = courses.get(entry.pool_length)
        if discipline is None or course is None:
            logger.warning(
                "Skipping result %s: unknown discipline %r or pool length %r",
                entry.output_id,
                entry.discipline_name,
                entry.pool_length,
            )
            continue

        swimmer = swimmers.get(entry.user_id)
        if swimmer is None:
            swimmer = _create_swimmer(db, entry.user_id)
            swimmers[entry.user_id] = swimmer
        pending.append((entry, swimmer, discipline, course))

    existing = _existing_result_keys(db, {swimmer.id for _, swimmer, _, _ in pending})
    added = 0
    for entry, swimmer, discipline, course in pending:
        result_date = entry.date.date()
        key = (
            swimmer.id,
            entry.time,
            discipline.id,
            course.id,
            entry.location,
            entry.output_id,
            entry.split_time,
            entry.relay_part,
            result_date,
            entry.points,
        )
        if key in existing:
            logger.debug("Result already exists, skipping: %s", entry.output_id)
            continue

        db.add(
            Result(
                swimmer_id=swimmer.id,
                discipline_id=discipline.id,
                course_id=course.id,
                time=entry.time,
                competition_location=entry.location,
                csps_result_id=entry.output_id,
                improvement=entry.improvement,
                comparison_to_best=entry.comparison_to_best,
                split_time=entry.split_time,
                relay_part=entry.relay_part,
                date=result_date,
                points=entry.points,
                age_at_result=result_date.year - swimmer.birth_year
                if swimmer.birth_year
                else None,
            )
        )
        existing.add(key)
        added += 1

    db.commit()
    return added


def iter_results_sync(
    db: Session,
    discipline_codes: Sequence[str],
    after_date: str,
    before_date: str,
) -> Iterator[tuple[str, str, int, int]]:
    """Fetch and save every page for the given disciplines, yielding (code, gender, page, added)."""
    disciplines = {d.code: d for d in db.scalars(select(Discipline))}
    courses = {c.length: c for c in db.scalars(select(Course))}

    for code in discipline_codes:
        for gender in GENDERS:
            page = 1
            while True:
                page_data = client.fetch_results_page(
                    code, after_date, before_date, gender, page, PER_PAGE
                )
                added = save_results(db, page_data.public_statistic_dtos, disciplines, courses)
                logger.info("%s %s page %d: %d new results", code, gender, page, added)
                yield code, gender, page, added

                if page * PER_PAGE >= page_data.number_of_results:
                    break
                page += 1
                wait_random(0.4, 0.6)
        wait_random(0.3, 0.6)


async def sync_results_generator(after_date: str, before_date: str):
    """Async generator that yields live updates for SSE. Owns its session."""
    db = SessionLocal()
    try:
        async for update in _sync_results_events(db, after_date, before_date):
            yield update
    finally:
        db.close()


async def _sync_results_events(db: Session, after_date: str, before_date: str):
    yield {
        "status": "syncing",
        "synced_count": 0,
        "message": "Načítám základní data...",
    }

    codes = list(db.scalars(select(Discipline.code)))
    total_added = 0
    current_code = ""
    progress = iter_results_sync(db, codes, after_date, before_date)

    while True:
        try:
            step = await asyncio.to_thread(next, progress, None)
        except Exception as e:
            yield {
                "status": "error",
                "synced_count": total_added,
                "message": f"Chyba u {current_code}: {str(e)}",
            }
            return

        if step is None:
            break

        current_code, gender, page, added = step
        total_added += added
        yield {
            "status": "syncing",
            "synced_count": total_added,
            "message": f"Zpracovávám {current_code} ({'Muži' if gender == 'MALE' else 'Ženy'}) - Strana {page}...",
        }

    yield {
        "status": "success",
        "synced_count": total_added,
        "message": f"Dokončeno. Uloženo {total_added} nových výsledků.",
    }


def sync_results(
    create_tables: bool,
    after_date: str = DEFAULT_AFTER_DATE,
    before_date: str = str(date.today()),
) -> None:
    """
    Entrypoint for syncing swimmer results from the statistics API.

    Args:
        after_date (str): Sync results after this date (YYYY-MM-DD).
        before_date (str): Sync results before this date (YYYY-MM-DD).
    """
    if create_tables:
        Base.metadata.create_all(bind=engine)
        logger.info("Tables created")

    db = SessionLocal()
    try:
        grouped_codes: dict[str, list[str]] = defaultdict(list)
        for code in db.scalars(select(Discipline.code)):
            grouped_codes[code.split(" ")[1]].append(code)

        for codes in grouped_codes.values():
            logger.info("Fetching results for disciplines: %s", ", ".join(codes))
            for _ in iter_results_sync(db, codes, after_date, before_date):
                pass
            wait_random(1.2, 2.2)
    finally:
        db.close()


def parse_args():
    parser = argparse.ArgumentParser(description="Sync swimmer results from API")

    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Create database tables before syncing",
        default=False,
    )
    parser.add_argument(
        "--after",
        type=str,
        help="Sync results after this date (YYYY-MM-DD)",
        default=DEFAULT_AFTER_DATE,
    )
    parser.add_argument(
        "--before",
        type=str,
        help="Sync results before this date (YYYY-MM-DD)",
        default=str(date.today()),
    )

    return parser.parse_args()


def check_date_format(date_str: str) -> bool:
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


if __name__ == "__main__":
    configure_cli_logging()
    args = parse_args()

    if not check_date_format(args.after) or not check_date_format(args.before):
        raise ValueError("Invalid date format. Use YYYY-MM-DD.")

    sync_results(args.create_tables, args.after, args.before)
