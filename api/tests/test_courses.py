from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from learning_api.models import Attempt, Course, Exercise, Lesson
from learning_api.sync import ChoiceFile, LessonFile, read_courses, save_courses

COURSE = "/courses/ai-at-work"
FIRST = read_courses()[0].lessons[0]
EXERCISE = FIRST.exercises[0]
ATTEMPTS = f"/exercises/{EXERCISE.id}/attempts"
RIGHT = next(choice for choice in EXERCISE.choices if choice.correct)
WRONG = next(choice for choice in EXERCISE.choices if not choice.correct)


def choose(choice: ChoiceFile) -> dict[str, str]:
    return {"id": str(uuid4()), "choice": choice.text, "learner": "ada@example.com"}


def solve(learner: TestClient, *lessons: LessonFile) -> None:
    for lesson in lessons:
        for exercise in lesson.exercises:
            right = next(choice for choice in exercise.choices if choice.correct)
            answer = learner.post(f"/exercises/{exercise.id}/attempts", json=choose(right))
            assert answer.json()["correct"]


def wait(db: Session, days: float) -> None:
    """Moves every answer into the past, as if this many days went by."""
    db.execute(update(Attempt).values(created_at=Attempt.created_at - timedelta(days)))
    db.commit()


def test_a_guest_reads_lessons_but_cannot_answer(client: TestClient) -> None:
    course = client.get(COURSE).json()
    for lesson in course["lessons"]:
        assert lesson["solved"] == 0
        assert client.get(f"{COURSE}/lessons/{lesson['id']}").status_code == 200
    assert course["next"] is None
    assert client.post(ATTEMPTS, json=choose(RIGHT)).status_code == 401
    assert client.get(f"{COURSE}/review").status_code == 401


def test_a_lesson_does_not_give_the_answers_away(client: TestClient) -> None:
    exercise = client.get(f"{COURSE}/lessons/{FIRST.id}").json()["exercises"][0]
    assert exercise == {
        "id": EXERCISE.id,
        "prompt": EXERCISE.prompt,
        "choices": [choice.text for choice in EXERCISE.choices],
        "solved": False,
    }


def test_every_answer_is_kept_and_a_right_one_counts(learner: TestClient, db: Session) -> None:
    wrong = learner.post(ATTEMPTS, json=choose(WRONG)).json()
    assert wrong == {"correct": False, "why": WRONG.why}
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 0

    assert learner.post(ATTEMPTS, json=choose(RIGHT)).json()["correct"]
    learner.post(ATTEMPTS, json=choose(WRONG))  # A later miss doesn't undo it.
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 1
    assert learner.get(f"{COURSE}/lessons/{FIRST.id}").json()["exercises"][0]["solved"]

    scores = db.scalars(select(Attempt.score).order_by(Attempt.created_at))
    assert list(scores) == [0, 1, 0]


def test_progress_belongs_to_one_learner(client: TestClient, learner: TestClient) -> None:
    learner.post(ATTEMPTS, json=choose(RIGHT))
    bob = client.post("/sign-up", json={"email": "bob@example.com", "password": "bob's password"})
    headers = {"Authorization": f"Bearer {bob.json()['token']}"}
    assert client.get(COURSE, headers=headers).json()["lessons"][0]["solved"] == 0
    assert client.get(COURSE).json()["lessons"][0]["solved"] == 0


def test_what_does_not_exist_is_refused(learner: TestClient) -> None:
    assert learner.get("/courses/none").status_code == 404
    assert learner.get(f"{COURSE}/lessons/none").status_code == 404
    assert learner.post("/exercises/none/attempts", json=choose(RIGHT)).status_code == 404


def test_an_answer_sent_twice_counts_once(
    client: TestClient, learner: TestClient, db: Session
) -> None:
    answer = choose(RIGHT)
    first, again = (learner.post(ATTEMPTS, json=answer) for _ in range(2))
    assert first.json() == again.json() == {"correct": True, "why": RIGHT.why}
    assert len(db.scalars(select(Attempt)).all()) == 1

    # The id can't be used for anything else.
    assert learner.post(ATTEMPTS, json={**answer, "choice": WRONG.text}).status_code == 409
    bob = client.post("/sign-up", json={"email": "bob@example.com", "password": "bob's password"})
    headers = {"Authorization": f"Bearer {bob.json()['token']}"}
    stolen = {**answer, "learner": "bob@example.com"}
    assert client.post(ATTEMPTS, json=stolen, headers=headers).status_code == 409


def test_an_answer_counts_only_for_the_learner_who_saw_the_page(
    client: TestClient, learner: TestClient, db: Session
) -> None:
    bob = client.post("/sign-up", json={"email": "bob@example.com", "password": "bob's password"})
    headers = {"Authorization": f"Bearer {bob.json()['token']}"}
    assert client.post(ATTEMPTS, json=choose(RIGHT), headers=headers).status_code == 403
    assert db.scalars(select(Attempt)).all() == []


def test_an_answer_means_the_same_after_the_choices_change(
    learner: TestClient, db: Session
) -> None:
    courses = read_courses()
    choices = courses[0].lessons[0].exercises[0].choices
    choices.reverse()
    save_courses(db, courses)
    assert learner.post(ATTEMPTS, json=choose(RIGHT)).json()["correct"]

    choices.remove(WRONG)
    save_courses(db, courses)
    assert learner.post(ATTEMPTS, json=choose(WRONG)).status_code == 409
    assert len(db.scalars(select(Attempt)).all()) == 1


def test_lessons_lead_to_the_next_one(client: TestClient) -> None:
    lessons = [lesson["id"] for lesson in client.get(COURSE).json()["lessons"]]
    following = [client.get(f"{COURSE}/lessons/{id}").json()["next"] for id in lessons]
    assert [link and link["id"] for link in following] == [*lessons[1:], None]


def test_removed_content_disappears_but_its_answers_stay(learner: TestClient, db: Session) -> None:
    learner.post(ATTEMPTS, json=choose(RIGHT))
    courses = read_courses()
    del courses[0].lessons[0].exercises[0]
    save_courses(db, courses)

    lesson = learner.get(f"{COURSE}/lessons/{FIRST.id}").json()
    assert EXERCISE.id not in [exercise["id"] for exercise in lesson["exercises"]]
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 0
    assert learner.post(ATTEMPTS, json=choose(RIGHT)).status_code == 404
    assert db.scalars(select(Attempt)).one().exercise_id == EXERCISE.id

    save_courses(db, read_courses())
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 1
    assert db.get(Exercise, EXERCISE.id, populate_existing=True).active


def add_course(db: Session, course: str, lesson: str, exercise: str) -> None:
    """A course that isn't in the files."""
    db.add(Course(id=course, title="Knots", summary="Tie them"))
    db.flush()
    db.add(Lesson(id=lesson, course_id=course, position=0, title="Bowline", summary="", body=""))
    db.flush()
    choices = [{"text": "Yes", "why": "It holds", "correct": True}]
    db.add(
        Exercise(
            id=exercise, lesson_id=lesson, position=0, prompt="Safe?", spec={"choices": choices}
        )
    )
    db.commit()


def test_updating_from_files_leaves_other_courses_alone(client: TestClient, db: Session) -> None:
    add_course(db, "knots", "bowline", "bowline-safe")
    before = client.get("/courses/knots/lessons/bowline").json()
    assert [exercise["id"] for exercise in before["exercises"]] == ["bowline-safe"]

    courses = read_courses()
    courses[0].id = "renamed"  # The old course disappears from the files.
    save_courses(db, courses)
    assert client.get(COURSE).status_code == 404
    assert client.get("/courses/knots/lessons/bowline").json() == before


@pytest.mark.parametrize("taken", ["course", "lesson", "exercise"])
def test_files_cannot_take_over_another_course(client: TestClient, db: Session, taken: str) -> None:
    add_course(db, "knots", "bowline", "bowline-safe")
    before = client.get("/courses/knots/lessons/bowline").json()
    courses = read_courses()
    match taken:
        case "course":
            courses[0].id = "knots"
        case "lesson":
            courses[0].lessons[0].id = "bowline"
        case "exercise":
            courses[0].lessons[0].exercises[0].id = "bowline-safe"
    with pytest.raises(ValueError, match="Another course already uses"):
        save_courses(db, courses)
    db.rollback()
    assert client.get("/courses/knots/lessons/bowline").json() == before
    assert client.get(COURSE).status_code == 200


def test_the_next_step_is_the_first_unfinished_lesson(learner: TestClient) -> None:
    lessons = read_courses()[0].lessons
    for lesson in lessons:
        assert learner.get(COURSE).json()["next"] == {
            "kind": "lesson",
            "lesson": {"id": lesson.id, "title": lesson.title},
        }
        solve(learner, lesson)
    rest = learner.get(COURSE).json()["next"]
    assert rest["kind"] == "rest"
    wait = datetime.fromisoformat(rest["review_at"]) - datetime.now(UTC)
    assert timedelta(hours=15) < wait < timedelta(hours=16)


def test_what_is_due_comes_first_and_leaves_once_answered(learner: TestClient, db: Session) -> None:
    solve(learner, FIRST)
    review = learner.get(f"{COURSE}/review").json()
    assert review["exercises"] == []
    assert datetime.fromisoformat(review["next_at"]) > datetime.now(UTC)

    wait(db, 1)
    assert learner.get(COURSE).json()["next"] == {"kind": "review", "exercises": 3}
    # All of it, so that nothing gives an answer away.
    assert learner.get(f"{COURSE}/review").json()["exercises"] == [
        {
            "id": exercise.id,
            "prompt": exercise.prompt,
            "choices": [choice.text for choice in exercise.choices],
            "solved": True,
            "lesson": {"id": FIRST.id, "title": FIRST.title},
        }
        for exercise in FIRST.exercises
    ]

    learner.post(ATTEMPTS, json=choose(WRONG))
    due = learner.get(f"{COURSE}/review").json()["exercises"]
    assert EXERCISE.id not in [exercise["id"] for exercise in due]
    solve(learner, FIRST)
    assert learner.get(COURSE).json()["next"]["kind"] == "lesson"


def test_mastery_grows_over_days_and_drops_after_a_miss(learner: TestClient, db: Session) -> None:
    def shown() -> tuple[int, float]:
        lesson = learner.get(COURSE).json()["lessons"][0]
        return lesson["solved"], round(lesson["mastery"], 2)

    assert shown() == (0, 0)
    for days, reached in ((0, 0.33), (1, 0.67), (3, 1)):
        wait(db, days)
        solve(learner, FIRST)
        assert shown() == (3, reached)
    learner.post(ATTEMPTS, json=choose(WRONG))
    assert shown() == (3, 0.67)


def test_removed_exercises_are_not_reviewed(learner: TestClient, db: Session) -> None:
    learner.post(ATTEMPTS, json=choose(RIGHT))
    wait(db, 1)
    courses = read_courses()
    del courses[0].lessons[0].exercises[0]
    save_courses(db, courses)
    assert learner.get(f"{COURSE}/review").json()["exercises"] == []
    assert learner.get(COURSE).json()["next"]["kind"] == "lesson"


def test_what_has_waited_longest_is_reviewed_first(learner: TestClient, db: Session) -> None:
    lessons = read_courses()[0].lessons[:3]
    for lesson in reversed(lessons):
        solve(learner, lesson)
        wait(db, 1)
    due = learner.get(f"{COURSE}/review").json()["exercises"]
    assert [exercise["lesson"]["id"] for exercise in due[::3]] == [
        lesson.id for lesson in reversed(lessons)
    ]
