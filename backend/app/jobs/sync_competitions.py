import argparse
import asyncio
import logging
from collections.abc import Sequence
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Base, SessionLocal, engine
from app.integrations.csps import client
from app.integrations.csps.schemas import CspsCompetition, CspsCompetitionTag
from app.jobs.utils import wait_random
from app.models import Competition, CompetitionTag
from app.core.logging import configure_cli_logging

logger = logging.getLogger(__name__)

EARLIEST_COMPETITION_YEAR = 2002


def filter_competitions_from_month(
    competitions: Sequence[CspsCompetition], year: int, month_from: int
) -> list[CspsCompetition]:
    """Keep competitions whose endDate falls on or after the first day of month_from."""
    cutoff = date(year, month_from, 1)
    return [c for c in competitions if c.end_date.date() >= cutoff]


def get_tag(db: Session, tag_data: CspsCompetitionTag) -> CompetitionTag:
    tag = db.scalars(
        select(CompetitionTag).where(
            CompetitionTag.csps_competition_tag_id == tag_data.competition_tag_id
        )
    ).first()
    if tag is None:
        raise ValueError(
            f"Tag '{tag_data.title}' (ID: {tag_data.competition_tag_id}) not found in database. "
            f"Please run 'python -m app.jobs.sync_competition_tags' first."
        )
    return tag


def store_competition(db: Session, comp_data: CspsCompetition) -> None:
    competition = db.scalars(
        select(Competition).where(Competition.csps_competition_id == comp_data.competition_id)
    ).first()

    is_new = competition is None
    if is_new:
        competition = Competition(csps_competition_id=comp_data.competition_id)
        db.add(competition)

    competition.title = comp_data.title
    competition.description = comp_data.description
    competition.sport = comp_data.sport
    competition.start_date = comp_data.start_date.date()
    competition.end_date = comp_data.end_date.date()
    competition.location = comp_data.location
    competition.location_region = comp_data.location_region
    competition.club_id = comp_data.club_id
    competition.competition_state = comp_data.competition_state
    competition.pool_length = comp_data.pool_length
    competition.has_plan = comp_data.has_plan
    competition.has_results = comp_data.has_results
    competition.plan_file_name = comp_data.plan_file_name
    competition.results_file_name = comp_data.results_file_name
    competition.stopwatch_type = comp_data.stopwatch_type
    competition.elapsed = comp_data.elapsed
    competition.irregular_pool = comp_data.irregular_pool
    competition.masters = comp_data.masters

    competition.tags = [get_tag(db, tag_data) for tag_data in comp_data.competition_tags]

    action = "Added" if is_new else "Updated"
    logger.info(
        "%s: %s (%s) - %s",
        action,
        competition.title,
        competition.location,
        competition.start_date,
    )


def sync_competitions(
    year: int | None = None, month_from: int | None = None, create_tables: bool = False
) -> int:
    """
    Sync competitions from CSPS API to database.

    Args:
        year: Year to sync. If None, syncs all years from EARLIEST_COMPETITION_YEAR to current year.
        month_from: If set (together with year), only store competitions ending
            on or after the first day of this month (1-12). Ignored when year is None.
        create_tables: If True, creates tables before syncing
    """
    if create_tables:
        Base.metadata.create_all(bind=engine)
        logger.info("Tables created")

    if month_from is not None and year is None:
        logger.info("--month is ignored when no specific year is given.")
        month_from = None

    years_to_sync = _years_to_sync(year)

    db = SessionLocal()
    try:
        total_competitions = 0
        for year_to_sync in years_to_sync:
            competitions = client.fetch_competitions(year_to_sync)
            if not competitions:
                logger.info("No competitions found for %s", year_to_sync)
                continue

            if month_from is not None:
                fetched_count = len(competitions)
                competitions = filter_competitions_from_month(
                    competitions, year_to_sync, month_from
                )
                logger.info(
                    "Filtering: %d/%d competitions end on or after %d-%02d-01",
                    len(competitions),
                    fetched_count,
                    year_to_sync,
                    month_from,
                )

            for comp_data in competitions:
                store_competition(db, comp_data)

            total_competitions += len(competitions)
            db.commit()
            logger.info("Synced %d competitions for %s", len(competitions), year_to_sync)
            wait_random(0.4, 0.8)

        logger.info("Successfully synced %d total competitions", total_competitions)
        return total_competitions
    except Exception:
        db.rollback()
        logger.exception("Error during competition sync")
        raise
    finally:
        db.close()


def _years_to_sync(year: int | None) -> list[int]:
    if year is None:
        return list(range(EARLIEST_COMPETITION_YEAR, datetime.now().year + 1))
    return [year]


async def sync_competitions_generator(year: int | None = None, month_from: int | None = None):
    """
    Async generator that wraps the sync logic to yield live updates for SSE.
    """
    yield {
        "status": "syncing",
        "synced_count": 0,
        "message": "Příprava synchronizace závodů...",
    }

    if year is None:
        month_from = None

    total_added = 0

    for y in _years_to_sync(year):
        month_suffix = f" (od {month_from}. měsíce)" if month_from else ""
        yield {
            "status": "syncing",
            "synced_count": total_added,
            "message": f"Stahuji závody pro rok {y}{month_suffix}...",
        }

        try:
            added = await asyncio.to_thread(sync_competitions, y, month_from, False)
            total_added += added
            await asyncio.sleep(0.5)
        except Exception as e:
            yield {
                "status": "error",
                "synced_count": total_added,
                "message": f"Chyba u roku {y}: {str(e)}",
            }
            return

    yield {
        "status": "success",
        "synced_count": total_added,
        "message": f"Dokončeno. Celkem uloženo/aktualizováno {total_added} závodů.",
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Sync competitions from CSPS API to database")

    parser.add_argument(
        "--year",
        type=int,
        help=f"Year of the competitions to sync (default: all years from {EARLIEST_COMPETITION_YEAR} to current)",
        default=None,
    )

    parser.add_argument(
        "--month",
        type=int,
        choices=range(1, 13),
        metavar="{1..12}",
        help="Only sync competitions ending on or after the first day of this month (requires --year)",
        default=None,
    )

    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Create database tables before syncing",
        default=False,
    )

    args = parser.parse_args()
    if args.month is not None and args.year is None:
        parser.error("--month requires --year")
    return args


if __name__ == "__main__":
    configure_cli_logging()
    args = parse_args()
    sync_competitions(args.year, args.month, args.create_tables)
