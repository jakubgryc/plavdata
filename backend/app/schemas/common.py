from app.schemas.base import ApiModel


class DisciplineOut(ApiModel):
    title: str
    code: str

    @classmethod
    def rename_freestyle(cls, discipline):
        length, abbrev = discipline.code.split()
        if abbrev == "K":
            return cls(title=discipline.title, code=length + " VZ")
        return cls(title=discipline.title, code=discipline.code)


class CourseOut(ApiModel):
    type: str
    length: int
