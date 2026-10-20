"""Request shapes for a student's skills and completed courses."""
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, field_validator

from app.common.types import StrictModel

SkillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
CourseCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
# ASSUMPTION: this grade scale is a guess. "F" is excluded: a failed course is not completed.
Grade = Literal["O", "A+", "A", "B+", "B", "C", "D"]


class SkillNamesIn(StrictModel):
    """Declared skills: the whole set. Duplicates (including via aliases) are caught later."""

    skills: Annotated[list[SkillName], Field(max_length=50)]


class ItemSkillNamesIn(StrictModel):
    """Skills claimed by one project or certification: the whole set."""

    skills: Annotated[list[SkillName], Field(max_length=20)]


class CourseEntryIn(StrictModel):
    code: CourseCode
    grade: Grade | None = None


class CoursesIn(StrictModel):
    courses: Annotated[list[CourseEntryIn], Field(max_length=60)]

    @field_validator("courses")
    @classmethod
    def no_duplicate_codes(cls, courses: list[CourseEntryIn]) -> list[CourseEntryIn]:
        codes = [course.code.lower() for course in courses]
        if len(set(codes)) != len(codes):
            raise ValueError("Each course may be listed only once.")
        return courses