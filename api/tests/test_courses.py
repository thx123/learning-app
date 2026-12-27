from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from learning_api.models import Attempt, Exercise
from learning_api.sync import read_courses, save_courses

COURSE = "/courses/ai-at-work"
FIRST = read_courses()[0].lessons[0]
EXERCISE = FIRST.exercises[0]
ATTEMPTS = f"/exercises/{EXERCISE.id}/attempts"
RIGHT = next(i for i, choice in enumerate(EXERCISE.choices) if choice.correct)
WRONG = next(i for i, choice in enumerate(EXERCISE.choices) if not choice.correct)


def test_a_guest_reads_lessons_but_cannot_answer(client: TestClient) -> None:
    course = client.get(COURSE).json()
    for lesson in course["lessons"]:
        assert lesson["solved"] == 0
        assert client.get(f"{COURSE}/lessons/{lesson['id']}").status_code == 200
    assert client.post(ATTEMPTS, json={"choice": RIGHT}).status_code == 401


def test_a_lesson_does_not_give_the_answers_away(client: TestClient) -> None:
    exercise = client.get(f"{COURSE}/lessons/{FIRST.id}").json()["exercises"][0]
    assert exercise == {
        "id": EXERCISE.id,
        "prompt": EXERCISE.prompt,
        "choices": [choice.text for choice in EXERCISE.choices],
        "solved": False,
    }


def test_every_answer_is_kept_and_a_right_one_counts(learner: TestClient, db: Session) -> None:
    wrong = learner.post(ATTEMPTS, json={"choice": WRONG}).json()
    assert wrong == {"correct": False, "why": EXERCISE.choices[WRONG].why}
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 0

    assert learner.post(ATTEMPTS, json={"choice": RIGHT}).json()["correct"]
    learner.post(ATTEMPTS, json={"choice": WRONG})  # A later miss doesn't undo it.
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 1
    assert learner.get(f"{COURSE}/lessons/{FIRST.id}").json()["exercises"][0]["solved"]

    scores = db.scalars(select(Attempt.score).order_by(Attempt.created_at))
    assert list(scores) == [0, 1, 0]


def test_progress_belongs_to_one_learner(client: TestClient, learner: TestClient) -> None:
    learner.post(ATTEMPTS, json={"choice": RIGHT})
    bob = client.post("/sign-up", json={"email": "bob@example.com", "password": "bob's password"})
    headers = {"Authorization": f"Bearer {bob.json()['token']}"}
    assert client.get(COURSE, headers=headers).json()["lessons"][0]["solved"] == 0
    assert client.get(COURSE).json()["lessons"][0]["solved"] == 0


def test_what_does_not_exist_is_refused(learner: TestClient) -> None:
    assert learner.get("/courses/none").status_code == 404
    assert learner.get(f"{COURSE}/lessons/none").status_code == 404
    assert learner.post("/exercises/none/attempts", json={"choice": 0}).status_code == 404
    for choice in (-1, len(EXERCISE.choices)):
        assert learner.post(ATTEMPTS, json={"choice": choice}).status_code == 422


def test_lessons_lead_to_the_next_one(client: TestClient) -> None:
    lessons = [lesson["id"] for lesson in client.get(COURSE).json()["lessons"]]
    following = [client.get(f"{COURSE}/lessons/{id}").json()["next"] for id in lessons]
    assert [link and link["id"] for link in following] == [*lessons[1:], None]


def test_removed_content_disappears_but_its_answers_stay(learner: TestClient, db: Session) -> None:
    learner.post(ATTEMPTS, json={"choice": RIGHT})
    courses = read_courses()
    del courses[0].lessons[0].exercises[0]
    save_courses(db, courses)

    lesson = learner.get(f"{COURSE}/lessons/{FIRST.id}").json()
    assert EXERCISE.id not in [exercise["id"] for exercise in lesson["exercises"]]
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 0
    assert learner.post(ATTEMPTS, json={"choice": RIGHT}).status_code == 404
    assert db.scalars(select(Attempt)).one().exercise_id == EXERCISE.id

    save_courses(db, read_courses())
    assert learner.get(COURSE).json()["lessons"][0]["solved"] == 1
    assert db.get(Exercise, EXERCISE.id, populate_existing=True).active
