from datetime import datetime

from pydantic import field_validator

from app.schemas.base import ApiModel, CamelModel

SPECIAL_CASES = {
    "Khim Anna": "Anna",
    "Le Ngoc Nhi": "Le",
}


class BaseSwimmerModel(ApiModel):
    @field_validator("name", "surname", check_fields=False)
    @classmethod
    def rename_special_cases(cls, value: str) -> str:
        return SPECIAL_CASES.get(value, value)


class BaseSwimmerOut(BaseSwimmerModel):
    id: int
    name: str
    surname: str


class GroupedSwimmersOut(ApiModel):
    group_id: int
    group: str  # Czech display name of the group
    swimmers: list[BaseSwimmerOut]


class SwimmerOut(BaseSwimmerModel):
    id: int
    name: str
    surname: str
    birth_year: int
    current_age: int | None = None
    group: str | None = None  # Czech display name of the swimmer's group
    sex: str

    @classmethod
    def with_age(cls, swimmer):
        current_year = datetime.now().year
        current_age = current_year - swimmer.birth_year
        return cls(
            id=swimmer.id,
            name=swimmer.name,
            surname=swimmer.surname,
            birth_year=swimmer.birth_year,
            current_age=current_age,
            group=swimmer.group_display_name,
            sex=swimmer.sex,
        )


class SwimmerBasicInfo(CamelModel):
    id: int
    csps_id: int
    name: str
    surname: str
    birth_year: int
    group: str | None = None  # Czech display name of the swimmer's group
    sex: str


class SwimmerSearchResult(CamelModel):
    id: int
    name: str
    surname: str
    group: str | None = None  # Czech display name of the swimmer's group
    birth_year: int
