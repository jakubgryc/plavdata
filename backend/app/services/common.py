from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.domain.disciplines import DB_FREESTYLE_SUFFIX, DISPLAY_FREESTYLE_SUFFIX, to_display_code
from app.models import ClubRecord, Discipline


def fetch_club_record_ids(db: Session, result_ids: list[int]) -> set[int]:
    if not result_ids:
        return set()
    rows = db.execute(
        select(ClubRecord.result_id).where(ClubRecord.result_id.in_(result_ids))
    ).all()
    return {r.result_id for r in rows}


def display_code_expression(column=Discipline.code):
    return case(
        (
            column.like(f"%{DB_FREESTYLE_SUFFIX}"),
            func.replace(column, DB_FREESTYLE_SUFFIX, DISPLAY_FREESTYLE_SUFFIX),
        ),
        else_=column,
    )


def build_result_entry(row, club_records_ids: set[int]) -> dict:
    previous_best = row.time + abs(row.comparison_to_best)
    performance = (
        round(abs(row.comparison_to_best) / previous_best, 4) if previous_best > 0 else 0.0
    )
    return {
        "discipline": row.discipline,
        "discipline_code": to_display_code(row.discipline_code),
        "time": row.time,
        "points": row.points,
        "improvement": bool(row.improvement),
        "comparison_to_best": row.comparison_to_best,
        "performance": performance,
        "relay_part": bool(row.relay_part),
        "club_record": row.result_id in club_records_ids,
    }
