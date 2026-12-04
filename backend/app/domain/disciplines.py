DB_FREESTYLE_SUFFIX = " K"
DISPLAY_FREESTYLE_SUFFIX = " VZ"


def to_display_code(db_code: str) -> str:
    if db_code.endswith(DB_FREESTYLE_SUFFIX):
        return db_code.removesuffix(DB_FREESTYLE_SUFFIX) + DISPLAY_FREESTYLE_SUFFIX
    return db_code


def to_db_code(display_code: str) -> str:
    if display_code.endswith(DISPLAY_FREESTYLE_SUFFIX):
        return display_code.removesuffix(DISPLAY_FREESTYLE_SUFFIX) + DB_FREESTYLE_SUFFIX
    return display_code
