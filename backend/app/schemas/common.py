from app.domain.disciplines import to_display_code
from app.schemas.base import ApiModel


class DisciplineOut(ApiModel):
    title: str
    code: str

    @classmethod
    def rename_freestyle(cls, discipline):
        return cls(title=discipline.title, code=to_display_code(discipline.code))


class CourseOut(ApiModel):
    type: str
    length: int
