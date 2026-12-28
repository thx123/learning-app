"""Copies the courses from content/ to the database: `python -m learning_api.sync`.

Each folder is a course: course.toml, then one file for each lesson, in the order of their names.
"""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import update
from sqlalchemy.orm import Session

from .db import engine
from .models import Course, Exercise, Lesson

CONTENT = Path(__file__).parent / "content"
Id = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
Text = Field(min_length=1)


class File(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChoiceFile(File):
    text: str = Text
    why: str = Text
    correct: bool = False


class ExerciseFile(File):
    id: str = Id
    prompt: str = Text
    choices: list[ChoiceFile] = Field(min_length=2)

    @model_validator(mode="after")
    def one_right_answer(self) -> ExerciseFile:
        if sum(choice.correct for choice in self.choices) != 1:
            raise ValueError(f"{self.id} needs exactly one correct choice")
        if len({choice.text for choice in self.choices}) != len(self.choices):
            raise ValueError(f"{self.id} has the same choice twice")
        return self


class LessonFile(File):
    id: str = Id
    title: str = Text
    summary: str = Text
    body: str = Text
    exercises: list[ExerciseFile] = Field(min_length=1)

    @field_validator("id")
    @classmethod
    def not_a_page(cls, id: str) -> str:
        if id == "review":
            raise ValueError("/courses/<course>/review/ is already a page")
        return id


class CourseFile(File):
    id: str = Id
    title: str = Text
    summary: str = Text
    lessons: list[LessonFile] = Field(min_length=1)


def read_courses(folder: Path = CONTENT) -> list[CourseFile]:
    def read(path: Path) -> dict:
        return tomllib.loads(path.read_text("utf-8"))

    courses = []
    for course in sorted(folder.glob("*/course.toml")):
        lessons = sorted(path for path in course.parent.glob("*.toml") if path != course)
        courses.append(CourseFile(**read(course), lessons=[read(path) for path in lessons]))

    if not courses:  # Saving nothing would hide every course.
        raise ValueError(f"There are no courses in {folder}")
    lessons = [lesson for course in courses for lesson in course.lessons]
    for ids in (
        [course.id for course in courses],
        [lesson.id for lesson in lessons],
        [exercise.id for lesson in lessons for exercise in lesson.exercises],
    ):
        if repeated := {id for id in ids if ids.count(id) > 1}:
            raise ValueError(f"Used more than once: {', '.join(sorted(repeated))}")
    return courses


def save_courses(db: Session, courses: list[CourseFile]) -> None:
    for table in (Course, Lesson, Exercise):
        db.execute(update(table).values(active=False))
    for course in courses:
        db.merge(Course(id=course.id, title=course.title, summary=course.summary, active=True))
        db.flush()
        for position, lesson in enumerate(course.lessons):
            fields = lesson.model_dump(exclude={"exercises"})
            db.merge(Lesson(**fields, course_id=course.id, position=position, active=True))
            db.flush()
            for place, exercise in enumerate(lesson.exercises):
                db.merge(
                    Exercise(
                        id=exercise.id,
                        lesson_id=lesson.id,
                        position=place,
                        prompt=exercise.prompt,
                        spec=exercise.model_dump(include={"choices"}),
                        active=True,
                    )
                )
    db.commit()


if __name__ == "__main__":
    with Session(engine) as session:
        save_courses(session, read_courses())
