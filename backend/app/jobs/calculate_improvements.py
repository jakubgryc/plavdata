import logging
from collections import defaultdict

from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Result
from app.core.logging import configure_cli_logging
from sqlalchemy import select

logger = logging.getLogger(__name__)


# Comparison value stored for a swimmer's first swim in an event: there is no earlier time to compare with.
FIRST_TIME_SENTINEL_MS = 4_500_000


def calculate_improvements():
    db: Session = SessionLocal()
    try:
        results = db.scalars(
            select(Result).order_by(
                Result.swimmer_id, Result.discipline_id, Result.course_id, Result.date
            )
        ).all()

        grouped_results = defaultdict(list)
        for result in results:
            key = (result.swimmer_id, result.discipline_id, result.course_id)
            grouped_results[key].append(result)

        for key, res_list in grouped_results.items():
            current_best = None
            for result in res_list:
                if current_best is None:
                    result.improvement = False
                    result.comparison_to_best = FIRST_TIME_SENTINEL_MS
                    current_best = result.time
                else:
                    result.comparison_to_best = current_best - result.time
                    if result.time < current_best:
                        result.improvement = True
                        current_best = result.time
                    else:
                        result.improvement = False

        db.commit()
        logger.info("Improvements calculated and updated successfully.")
    except Exception:
        db.rollback()
        logger.exception("Error calculating improvements")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    configure_cli_logging()
    calculate_improvements()
