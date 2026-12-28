"""Checks that files which must agree with the code still do."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from learning_api.openapi import describe
from learning_api.sync import read_courses


def test_the_migrations_match_the_models(alembic_config: Config) -> None:
    command.check(alembic_config)


def test_the_api_description_is_up_to_date() -> None:
    saved = Path(__file__).parents[1] / "openapi.json"
    assert saved.read_text() == describe(), "Run `make types`"


LESSON = """
id = "one"
title = "One"
summary = "A lesson"
body = "Text"

[[exercises]]
id = "one-1"
prompt = "Which?"
choices = [
  { text = "This", why = "Yes", correct = true },
  { text = "That", why = "No" },
]
"""


@pytest.mark.parametrize(
    ("before", "after", "problem"),
    [
        (", correct = true", "", "exactly one correct choice"),
        ('why = "No"', 'why = "No", correct = true', "exactly one correct choice"),
        ('"That"', '"This"', "the same choice twice"),
        ("prompt", "promt", "promt"),
        ('id = "one"', 'id = "review"', "already a page"),
    ],
)
def test_mistakes_in_a_lesson_are_found(
    tmp_path: Path, before: str, after: str, problem: str
) -> None:
    course = tmp_path / "course"
    course.mkdir()
    (course / "course.toml").write_text('id = "c"\ntitle = "C"\nsummary = "A course"')
    (course / "1.toml").write_text(LESSON)
    assert read_courses(tmp_path)[0].lessons[0].id == "one"

    (course / "1.toml").write_text(LESSON.replace(before, after))
    with pytest.raises(ValueError, match=problem):
        read_courses(tmp_path)


def test_an_id_is_used_once(tmp_path: Path) -> None:
    course = tmp_path / "course"
    course.mkdir()
    (course / "course.toml").write_text('id = "c"\ntitle = "C"\nsummary = "A course"')
    (course / "1.toml").write_text(LESSON)
    (course / "2.toml").write_text(LESSON)
    with pytest.raises(ValueError, match="Used more than once: one"):
        read_courses(tmp_path)


def test_a_missing_folder_does_not_hide_every_course(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="There are no courses"):
        read_courses(tmp_path / "missing")
