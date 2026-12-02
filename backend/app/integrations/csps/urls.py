from urllib.parse import urlencode

from app.core.config import get_settings

CSPS_BASE_URL = "https://vysledky.czechswimming.cz"
CSPS_REST_URL = f"{CSPS_BASE_URL}/cz.zma.csps.portal.rest/api/public"

COMPETITIONS_API_URL = f"{CSPS_REST_URL}/competitions"
COMPETITIONS_REFERER_URL = f"{CSPS_BASE_URL}/souteze"
COMPETITION_TAGS_API_URL = f"{CSPS_REST_URL}/competition-tags"
RESULTS_API_URL = f"{CSPS_REST_URL}/statistics"
RESULTS_REFERER_URL = f"{CSPS_BASE_URL}/statistiky"
USER_PROFILE_API_URL = f"{CSPS_REST_URL}/user-profiles"
USER_PROFILE_REFERER_URL = f"{CSPS_BASE_URL}/lide/{{}}"


def competitions_url(year: int) -> str:
    return f"{COMPETITIONS_API_URL}?{urlencode({'year': year})}"


def results_url(
    discipline_code: str,
    start_date: str,
    end_date: str,
    gender: str,
    page: int,
    per_page: int,
) -> str:
    params = {
        "clubAbbrevs": get_settings().target_club,
        "disciplineAbbrev": discipline_code,
        "endDate": end_date,
        "gender": gender,
        "masters": "false",
        "ageFrom": 1,
        "ageTo": 99,
        "onlyBestResults": "false",
        "page": page,
        "perPage": per_page,
        "startDate": start_date,
    }
    return f"{RESULTS_API_URL}?{urlencode(params)}"


def user_profile_url(csps_id: int) -> str:
    return f"{USER_PROFILE_API_URL}/{csps_id}"
