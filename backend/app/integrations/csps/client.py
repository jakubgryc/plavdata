from typing import Any

import requests

from app.integrations.csps import urls
from app.integrations.csps.config import HEADERS
from app.integrations.csps.schemas import (
    CspsCompetition,
    CspsCompetitionTag,
    CspsResultsPage,
    CspsUserProfile,
)


def _get_json(url: str, referer: str, timeout: float) -> Any:
    headers = {**HEADERS, "Referer": referer}
    response = requests.get(url, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()


def fetch_results_page(
    discipline_code: str,
    start_date: str,
    end_date: str,
    gender: str,
    page: int,
    per_page: int,
) -> CspsResultsPage:
    url = urls.results_url(discipline_code, start_date, end_date, gender, page, per_page)
    data = _get_json(url, referer=url, timeout=10)
    return CspsResultsPage.model_validate(data)


def fetch_competitions(year: int) -> list[CspsCompetition]:
    data = _get_json(
        urls.competitions_url(year),
        referer=urls.COMPETITIONS_REFERER_URL,
        timeout=10,
    )
    return [CspsCompetition.model_validate(item) for item in data]


def fetch_competition_tags() -> list[CspsCompetitionTag]:
    data = _get_json(
        urls.COMPETITION_TAGS_API_URL,
        referer=urls.COMPETITIONS_REFERER_URL,
        timeout=10,
    )
    return [CspsCompetitionTag.model_validate(item) for item in data]


def fetch_user_profile(csps_id: int) -> CspsUserProfile:
    data = _get_json(
        urls.user_profile_url(csps_id),
        referer=urls.USER_PROFILE_REFERER_URL.format(csps_id),
        timeout=10,
    )
    return CspsUserProfile.model_validate(data)
