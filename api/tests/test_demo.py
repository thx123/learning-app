import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from draft_now import draft
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from test_forward import Temporal

from learning_api import demo
from learning_api.db import engine
from learning_api.demo import add_link, clean_up, stop_link
from learning_api.forward import Forwarder
from learning_api.main import app
from learning_api.models import (
    AiCall,
    Course,
    Draft,
    Lesson,
    Space,
    Suggestion,
    User,
)
from learning_api.samples import read_samples


def ask(source: str = read_samples()[0].source) -> dict[str, str]:
    return {"id": str(uuid4()), "source": source, "audience": "Sales"}


@pytest.fixture
def code(db: Session) -> str:
    return add_link(db, "Harbor Lane", days=30, guests=3)


def come(client: TestClient, code: str) -> tuple[TestClient, str]:
    """A guest's browser, and the course that they start with."""
    reply = client.post(f"/demo/{code}/start")
    assert reply.status_code == 201, reply.text
    token = reply.json()["token"]["token"]
    guest = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    return guest, reply.json()["course_id"]


def end_every_space(db: Session) -> None:
    db.execute(update(Space).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()


def test_a_guest_starts_with_a_published_course(client: TestClient, code: str) -> None:
    assert client.get(f"/demo/{code}").json() == {"is_open": True, "days": 7}
    guest, course = come(client, code)
    me = guest.get("/me").json()
    assert me["editor"] and me["guest_until"] and me["email"].startswith("Guest ")
    draft = guest.get(f"/studio/courses/{course}").json()
    assert (draft["published"], draft["problems"]) == (True, [])
    assert guest.get(f"/courses/{course}").status_code == 200


def test_a_guest_can_do_the_whole_round(client: TestClient, code: str, db: Session) -> None:
    guest, course = come(client, code)
    path = f"/studio/courses/{course}"
    id = guest.post(f"{path}/suggestions", json=ask()).json()["id"]
    draft(UUID(id))
    keep = {"round": 1, "sentences": [0, 1], "questions": [0]}
    assert guest.post(f"{path}/suggestions/{id}/add", json=keep).status_code == 200
    assert guest.post(f"{path}/versions", json={"revision": 2}).json()["number"] == 2
    version = guest.get(f"{path}/versions/2").json()
    assert [change["kind"] for change in version["changes"]] == ["same", "new"]
    assert guest.post(f"{path}/versions/2/decision", json={"approve": True}).status_code == 200

    lesson = guest.get(f"/courses/{course}").json()["lessons"][1]["id"]
    exercise = guest.get(f"/courses/{course}/lessons/{lesson}").json()["exercises"][0]
    answer = {
        "id": "6b0f2f0e-6a53-4f0c-9d6f-0d3c5f0c7a11",
        "choice": exercise["choices"][1],
        "learner": guest.get("/me").json()["email"],
    }
    assert guest.post(f"/exercises/{exercise['id']}/attempts", json=answer).json()["correct"]


def test_nobody_else_sees_what_a_guest_makes(
    client: TestClient, code: str, editor: TestClient
) -> None:
    guest, course = come(client, code)
    other, others_course = come(client, code)
    id = guest.post(f"/studio/courses/{course}/suggestions", json=ask()).json()["id"]
    lesson = guest.get(f"/courses/{course}").json()["lessons"][0]["id"]
    exercise = guest.get(f"/courses/{course}/lessons/{lesson}").json()["exercises"][0]
    draft = guest.get(f"/studio/courses/{course}").json()
    save = {"revision": draft["revision"], "content": draft["content"]}
    path = f"/studio/courses/{course}"

    for stranger in (other, editor, client):
        name = stranger.get("/me").json().get("email", "")
        answer = {
            "id": "6b0f2f0e-6a53-4f0c-9d6f-0d3c5f0c7a11",
            "choice": exercise["choices"][0],
            "learner": name,
        }
        refused = 401 if stranger is client else 404
        for method, address, body, expected in [
            ("GET", f"/courses/{course}", None, 404),
            ("GET", f"/courses/{course}/lessons/{lesson}", None, 404),
            ("POST", f"/exercises/{exercise['id']}/attempts", answer, refused),
            ("GET", path, None, refused),
            ("POST", path, save, refused),
            ("POST", f"{path}/versions", {"revision": 1}, refused),
            ("GET", f"{path}/versions/1", None, refused),
            ("POST", f"{path}/versions/1/decision", {"approve": True}, refused),
            ("POST", f"{path}/take-down", {}, refused),
            ("POST", f"{path}/suggestions", ask(), refused),
            ("GET", f"{path}/suggestions/{id}", None, refused),
            ("POST", f"{path}/suggestions/{id}/again", {"round": 1}, refused),
            (
                "POST",
                f"{path}/suggestions/{id}/add",
                {"round": 1, "sentences": [0], "questions": []},
                refused,
            ),
            ("POST", f"{path}/suggestions/{id}/discard", {"round": 1}, refused),
        ]:
            reply = stranger.request(method, address, json=body)
            assert reply.status_code == expected, (address, reply.text)
        assert course not in [listed["id"] for listed in stranger.get("/courses").json()]

    assert [listed["id"] for listed in other.get("/studio/courses").json()] == [others_course]
    assert editor.get("/studio/courses").json() == []
    assert course in [listed["id"] for listed in guest.get("/courses").json()]


def test_a_guest_does_not_see_the_editors_drafts(
    client: TestClient, code: str, editor: TestClient
) -> None:
    course = editor.post("/studio/courses", json={"title": "Not finished"}).json()["id"]
    guest, _ = come(client, code)
    assert guest.get(f"/studio/courses/{course}").status_code == 404
    assert len(guest.get("/studio/courses").json()) == 1


def test_every_studio_route_with_a_course_is_checked_above() -> None:
    """If this fails, add the new route to test_nobody_else_sees_what_a_guest_makes."""
    routes = {
        (method, path)
        for path, methods in app.openapi()["paths"].items()
        for method in methods
        if path.startswith("/studio/courses/{course_id}")
    }
    assert len(routes) == 11


def test_a_link_ends(client: TestClient, code: str, db: Session) -> None:
    for _ in range(3):
        come(client, code)
    assert client.get(f"/demo/{code}").json()["is_open"] is False
    assert client.post(f"/demo/{code}/start").status_code == 409
    old = add_link(db, "Last month", days=0, guests=5)
    assert client.post(f"/demo/{old}/start").status_code == 409
    assert client.get("/demo/nothing").status_code == 404


def test_a_guest_cannot_fill_the_database(
    client: TestClient, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    guest, course = come(client, code)
    for _ in range(4):
        assert guest.post("/studio/courses", json={"title": "More"}).status_code == 201
    assert guest.post("/studio/courses", json={"title": "More"}).status_code == 409
    replies = [
        guest.post(f"/studio/courses/{course}/versions", json={"revision": 1}).status_code
        for _ in range(20)
    ]
    assert replies == [201] * 19 + [409]


def test_guests_share_little_of_the_money(
    client: TestClient, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI", "gemini")
    guest, course = come(client, code)
    path = f"/studio/courses/{course}/suggestions"
    assert guest.post(path, json=ask()).json()["prepared"] is True
    own = "What we learned from a year of calls. " * 10
    assert [guest.post(path, json=ask(own)).status_code for _ in range(4)] == [201, 201, 201, 409]
    assert guest.post(path, json=ask()).status_code == 201


def test_asking_for_everything_at_once_does_not_help(
    client: TestClient, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI", "gemini")
    guest, course = come(client, code)
    more = [guest.post("/studio/courses", json={"title": "More"}).json()["id"] for _ in range(4)]
    own = "What we learned from a year of calls. " * 10

    def suggest(course: str) -> int:
        reply = guest.post(f"/studio/courses/{course}/suggestions", json=ask(own))
        return reply.status_code

    with ThreadPoolExecutor(5) as threads:
        assert sorted(threads.map(suggest, [course, *more])) == [201, 201, 201, 409, 409]


def test_a_space_goes_with_everything_in_it(
    client: TestClient, code: str, db: Session, editor: TestClient
) -> None:
    kept = editor.post("/studio/courses", json={"title": "Stays"}).json()["id"]
    guest, course = come(client, code)
    id = guest.post(f"/studio/courses/{course}/suggestions", json=ask()).json()["id"]
    db.add(
        AiCall(
            suggestion_id=UUID(id),
            step="1.1 write",
            cost=1,
            is_open=False,
            reply={"title": "Theirs"},
        )
    )
    db.commit()
    temporal: Any = Temporal()
    forwarder = Forwarder(engine, temporal)
    asyncio.run(forwarder.forward())

    # A review that nobody decides on.
    path = f"/studio/courses/{course}"
    draft = guest.get(path).json()
    draft["content"]["summary"] = "Changed"
    save = {"revision": draft["revision"], "content": draft["content"]}
    revision = guest.post(path, json=save).json()["revision"]
    guest.post(f"{path}/versions", json={"revision": revision})
    asyncio.run(forwarder.forward())

    end_every_space(db)
    clean_up(db)  # The workflows have to end first.
    assert db.scalar(select(func.count()).select_from(Suggestion)) == 1
    asyncio.run(forwarder.forward())
    assert [options["start_signal_args"][0] for _, options in temporal.sent[-2:]] == [
        {"rounds": 1, "closed": True},
        {"state": "replaced"},
    ]
    clean_up(db)

    for table in (Space, Suggestion):
        assert db.scalar(select(func.count()).select_from(table)) == 0
    assert db.scalars(select(User.email)).all() == ["ada@example.com"]
    assert db.scalars(select(Draft.course_id)).all() == [kept]
    assert db.get(Course, course) is None
    assert (
        db.scalar(select(func.count()).select_from(Lesson).where(Lesson.course_id == course)) == 0
    )
    call = db.scalars(select(AiCall)).one()
    assert (call.cost, call.reply) == (1, None)
    # The link counts everyone who came, so it can't be used forever.
    assert client.get(f"/demo/{code}").json()["is_open"] is True
    assert db.scalar(select(demo.DemoLink.guests)) == 1


def test_a_space_waits_for_a_review_that_may_have_a_workflow(
    client: TestClient, code: str, db: Session
) -> None:
    come(client, code)
    temporal: Any = Temporal()

    def crash() -> None:
        raise KeyboardInterrupt

    temporal.meanwhile = crash  # Once the workflow has started, before `told` is saved.
    forwarder = Forwarder(engine, temporal)
    with pytest.raises(KeyboardInterrupt):
        asyncio.run(forwarder.forward())
    temporal.meanwhile = lambda: None

    end_every_space(db)
    clean_up(db)
    assert db.scalar(select(func.count()).select_from(Space)) == 1
    asyncio.run(forwarder.forward())
    clean_up(db)
    assert db.scalar(select(func.count()).select_from(Space)) == 0


def test_a_guest_whose_time_is_over_is_signed_out(client: TestClient, db: Session) -> None:
    code = add_link(db, "Short", days=30, guests=1)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(demo, "STAY", timedelta(seconds=-1))
        guest, _ = come(client, code)
    assert guest.get("/me").status_code == 401


def test_stopping_a_link_ends_its_guests(client: TestClient, code: str, db: Session) -> None:
    guest, _ = come(client, code)
    other_code = add_link(db, "Someone else", days=30, guests=3)
    other, _ = come(client, other_code)
    assert not stop_link(db, "Nobody")
    assert stop_link(db, "Harbor Lane")
    assert guest.get("/me").status_code == 401
    assert client.post(f"/demo/{code}/start").status_code == 409
    temporal: Any = Temporal()
    asyncio.run(Forwarder(engine, temporal).forward())  # The workflows have to end first.
    clean_up(db)
    assert db.scalar(select(func.count()).select_from(Space)) == 1
    assert other.get("/studio/courses").status_code == 200


def test_a_public_demo_has_no_accounts(
    client: TestClient, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_ONLY", "1")
    account = {"email": "ada@example.com", "password": "correct horse battery"}
    assert client.post("/sign-up", json=account).status_code == 403
    assert client.post("/sign-in", json=account).status_code == 403
    come(client, code)


def test_nobody_signs_in_as_a_guest(client: TestClient, code: str) -> None:
    guest, _ = come(client, code)
    name = guest.get("/me").json()["email"]
    reply = client.post("/sign-in", json={"email": name, "password": "none none none"})
    assert reply.status_code == 422


RIGHT = ("The one with regular releases and answered bug reports", "Write the six lines yourself")


def answer_all(guest: TestClient, course: str, right: bool = True) -> None:
    lesson = guest.get(f"/courses/{course}").json()["lessons"][0]["id"]
    for exercise in guest.get(f"/courses/{course}/lessons/{lesson}").json()["exercises"]:
        choice = next(text for text in exercise["choices"] if (text in RIGHT) == right)
        name = guest.get("/me").json()["email"]
        body = {"id": str(uuid4()), "choice": choice, "learner": name}
        reply = guest.post(f"/exercises/{exercise['id']}/attempts", json=body)
        assert reply.json()["correct"] == right


def test_a_guest_finishes_a_course(client: TestClient, code: str) -> None:
    guest, course = come(client, code)

    def next_step() -> str:
        return guest.get(f"/courses/{course}").json()["next"]["kind"]

    answer_all(guest, course, right=False)
    assert next_step() == "lesson"
    answer_all(guest, course)
    assert next_step() == "finished"
