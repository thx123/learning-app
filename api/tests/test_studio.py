import json
from copy import deepcopy
from typing import Any
from uuid import uuid4

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from learning_api.accounts import require_editor
from learning_api.editors import set_editor
from learning_api.main import app
from learning_api.models import Course, Lesson
from learning_api.studio import router
from learning_api.suggestions import router as suggestions
from learning_api.sync import read_courses, save_courses

RIGHT = "One detail about the buyer's own week"
WRONG = "A list of every feature"
QUESTION = {
    "prompt": "What should a first email open with?",
    "choices": [
        {"text": WRONG, "why": "Nobody asked for it.", "correct": False},
        {"text": RIGHT, "why": "It shows that you looked.", "correct": True},
    ],
}
LESSON = {
    "title": "Write a first email",
    "summary": "Get a reply from a busy buyer.",
    "body": "Start with **them**.\n\nThen ask one question.",
    "exercises": [QUESTION],
}
CONTENT = {"title": "AI for sales", "summary": "Sell with AI.", "lessons": [LESSON]}


def sign_up(client: TestClient, email: str) -> TestClient:
    token = client.post("/sign-up", json={"email": email, "password": "correct horse battery"})
    return TestClient(app, headers={"Authorization": f"Bearer {token.json()['token']}"})


def start(editor: TestClient, content: dict[str, Any] = CONTENT) -> dict[str, Any]:
    draft = editor.post("/studio/courses", json={"title": content["title"]}).json()
    return save(editor, draft, content)


def save(editor: TestClient, draft: dict[str, Any], content: dict[str, Any]) -> dict[str, Any]:
    reply = editor.post(
        f"/studio/courses/{draft['id']}",
        json={"revision": draft["revision"], "content": content},
    )
    assert reply.status_code == 200, reply.text
    return reply.json()


def send(editor: TestClient, course: str) -> int:
    revision = editor.get(f"/studio/courses/{course}").json()["revision"]
    reply = editor.post(f"/studio/courses/{course}/versions", json={"revision": revision})
    assert reply.status_code == 201, reply.text
    return reply.json()["number"]


def decide(editor: TestClient, course: str, number: int, approve: bool = True, note: str = ""):
    return editor.post(
        f"/studio/courses/{course}/versions/{number}/decision",
        json={"approve": approve, "note": note},
    )


def publish(editor: TestClient, course: str) -> int:
    number = send(editor, course)
    assert decide(editor, course, number).status_code == 200
    return number


def answer(learner: TestClient, exercise: str, choice: str) -> Any:
    return learner.post(
        f"/exercises/{exercise}/attempts",
        json={"id": str(uuid4()), "choice": choice, "learner": "ada@example.com"},
    )


def test_only_editors_may_use_the_studio(client: TestClient, editor: TestClient) -> None:
    draft = start(editor)
    number = send(editor, draft["id"])
    bob = sign_up(client, "bob@example.com")
    course = f"/studio/courses/{draft['id']}"
    for method, path, body in (
        ("GET", "/studio/courses", None),
        ("POST", "/studio/courses", {"title": "Mine"}),
        ("GET", course, None),
        ("POST", course, {"revision": draft["revision"], "content": CONTENT}),
        ("POST", f"{course}/versions", {"revision": draft["revision"]}),
        ("GET", f"{course}/versions/{number}", None),
        ("POST", f"{course}/versions/{number}/decision", {"approve": True}),
        ("POST", f"{course}/take-down", None),
    ):
        assert client.request(method, path, json=body).status_code == 401
        assert bob.request(method, path, json=body).status_code == 403
    assert client.get(f"/courses/{draft['id']}").status_code == 404


def test_every_studio_route_asks_for_an_editor() -> None:
    """So that a new route can't forget it."""
    assert router.routes
    for route in [*router.routes, *suggestions.routes]:
        assert isinstance(route, APIRoute)
        needs = [needed.call for needed in route.dependant.dependencies]
        assert require_editor in needs, route.path


def test_editors_are_added_and_removed(
    client: TestClient, learner: TestClient, db: Session
) -> None:
    assert learner.get("/me").json() == {
        "email": "ada@example.com",
        "editor": False,
        "guest_until": None,
    }
    assert not set_editor(db, "nobody@example.com", True)
    set_editor(db, "ada@example.com", True)
    assert learner.get("/me").json()["editor"]
    set_editor(db, "ada@example.com", False)
    assert learner.get("/studio/courses").status_code == 403


def test_learners_see_a_course_only_once_it_is_approved(
    client: TestClient, editor: TestClient
) -> None:
    draft = start(editor)
    course = f"/courses/{draft['id']}"
    assert client.get(course).status_code == 404
    number = send(editor, draft["id"])
    assert client.get(course).status_code == 404
    assert draft["id"] not in [found["id"] for found in client.get("/courses").json()]

    assert decide(editor, draft["id"], number).json()["state"] == "approved"
    assert client.get(course).json()["title"] == "AI for sales"
    listed = client.get("/courses").json()
    assert [found["id"] for found in listed] == ["ai-at-work", draft["id"]]
    assert listed[1] == {
        "id": draft["id"],
        "title": "AI for sales",
        "summary": "Sell with AI.",
        "lessons": 1,
    }
    lesson = draft["content"]["lessons"][0]
    shown = client.get(f"{course}/lessons/{lesson['id']}").json()
    assert shown["body"] == LESSON["body"]
    assert shown["exercises"][0]["choices"] == [WRONG, RIGHT]
    result = answer(editor, lesson["exercises"][0]["id"], RIGHT).json()
    assert result == {"correct": True, "why": "It shows that you looked."}


def test_what_was_approved_is_what_learners_get(client: TestClient, editor: TestClient) -> None:
    draft = start(editor)
    number = send(editor, draft["id"])
    draft = editor.get(f"/studio/courses/{draft['id']}").json()
    save(editor, draft, {**draft["content"], "title": "Changed after it was sent"})
    decide(editor, draft["id"], number)
    assert client.get(f"/courses/{draft['id']}").json()["title"] == "AI for sales"


def test_sending_again_replaces_the_version_that_waits(editor: TestClient) -> None:
    course = start(editor)["id"]
    first, second = send(editor, course), send(editor, course)
    assert (first, second) == (1, 2)
    assert decide(editor, course, first).status_code == 409
    assert decide(editor, course, second).status_code == 200
    assert decide(editor, course, second).status_code == 409  # Only once.
    versions = editor.get(f"/studio/courses/{course}").json()["versions"]
    assert [version["state"] for version in versions] == ["approved", "replaced"]


def test_a_returned_version_says_why_and_is_not_published(
    client: TestClient, editor: TestClient
) -> None:
    course = start(editor)["id"]
    number = send(editor, course)
    assert decide(editor, course, number, approve=False, note="  ").status_code == 400
    returned = decide(editor, course, number, approve=False, note="Add a source.").json()
    assert (returned["state"], returned["note"]) == ("returned", "Add a source.")
    assert returned["decided_by"] == "ada@example.com"
    assert client.get(f"/courses/{course}").status_code == 404
    assert editor.get(f"/studio/courses/{course}").json()["versions"][0]["note"] == "Add a source."


def test_an_old_page_does_not_overwrite_newer_work(editor: TestClient) -> None:
    draft = start(editor)
    save(editor, draft, {**draft["content"], "summary": "Newer"})
    stale = {"revision": draft["revision"], "content": draft["content"]}
    course = f"/studio/courses/{draft['id']}"
    assert editor.post(course, json=stale).status_code == 409
    revision = {"revision": draft["revision"]}
    assert editor.post(f"{course}/versions", json=revision).status_code == 409
    assert editor.get(course).json()["content"]["summary"] == "Newer"


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda c: c.update(summary="  "), "The course needs a summary."),
        (lambda c: c.update(lessons=[]), "The course needs a lesson."),
        (lambda c: c["lessons"][0].update(body=" \n"), "Lesson 1 needs text."),
        (lambda c: c["lessons"][0].update(exercises=[]), "Lesson 1 needs a question."),
        (lambda c: question(c).update(prompt=""), "question 1 is empty."),
        (lambda c: question(c)["choices"].pop(0), "question 1 needs at least two choices."),
        (lambda c: first_choice(c).update(text=""), "question 1 has an empty choice."),
        (
            lambda c: first_choice(c).update(text=f"{RIGHT} "),
            "question 1 has the same choice twice.",
        ),
        (lambda c: first_choice(c).update(correct=True), "question 1 needs one right answer."),
        (lambda c: first_choice(c).update(why=""), "question 1 needs a reason for each choice."),
    ],
)
def test_an_unfinished_course_is_saved_but_not_reviewed(
    editor: TestClient, change: Any, problem: str
) -> None:
    content = deepcopy(CONTENT)
    change(content)
    draft = start(editor, content)
    assert [found.removeprefix("Lesson 1, ") for found in draft["problems"]] == [problem]
    reply = editor.post(
        f"/studio/courses/{draft['id']}/versions", json={"revision": draft["revision"]}
    )
    assert reply.status_code == 409


def question(content: dict[str, Any]) -> dict[str, Any]:
    return content["lessons"][0]["exercises"][0]


def first_choice(content: dict[str, Any]) -> dict[str, Any]:
    return question(content)["choices"][0]


def test_a_course_cannot_take_over_another(client: TestClient, editor: TestClient) -> None:
    official = read_courses()[0].lessons[0]
    before = client.get(f"/courses/ai-at-work/lessons/{official.id}").json()
    content = deepcopy(CONTENT)
    content["lessons"][0]["id"] = official.id
    question(content)["id"] = official.exercises[0].id
    draft = start(editor, content)
    assert draft["content"]["lessons"][0]["id"].startswith("write-a-first-email-")
    assert question(draft["content"])["id"] != official.exercises[0].id
    publish(editor, draft["id"])
    assert client.get(f"/courses/ai-at-work/lessons/{official.id}").json() == before

    # Nor can one lesson be there twice.
    twice = {**draft["content"], "lessons": draft["content"]["lessons"] * 2}
    lessons = save(editor, editor.get(f"/studio/courses/{draft['id']}").json(), twice)
    ids = [lesson["id"] for lesson in lessons["content"]["lessons"]]
    assert ids[0] == draft["content"]["lessons"][0]["id"] and ids[1] != ids[0]


def edit(editor: TestClient, course: str, change: Any) -> dict[str, Any]:
    draft = editor.get(f"/studio/courses/{course}").json()
    change(draft["content"])
    return save(editor, draft, draft["content"])


def shown(editor: TestClient, course: str) -> tuple[str, bool]:
    """The first question that learners get: its id, and whether this one has solved it."""
    lesson = editor.get(f"/courses/{course}").json()["lessons"][0]["id"]
    exercise = editor.get(f"/courses/{course}/lessons/{lesson}").json()["exercises"][0]
    return exercise["id"], exercise["solved"]


def reword(content: dict[str, Any]) -> None:
    question(content)["prompt"] = "What should your first email open with?"


def swap(content: dict[str, Any]) -> None:
    for choice in question(content)["choices"]:
        choice["correct"] = not choice["correct"]


def rewrite(content: dict[str, Any]) -> None:
    question(content)["prompt"] = "When is it best to follow up on an email?"


def answer_differently(content: dict[str, Any]) -> None:
    question(content)["choices"][1]["text"] = "Your price"


def test_progress_survives_a_small_edit(editor: TestClient) -> None:
    course = start(editor)["id"]
    publish(editor, course)
    first, _ = shown(editor, course)
    answer(editor, first, RIGHT)
    edit(editor, course, reword)
    number = publish(editor, course)
    assert shown(editor, course) == (first, True)
    assert editor.get(f"/studio/courses/{course}/versions/{number}").json()["restarts"] == []


@pytest.mark.parametrize("change", [swap, rewrite, answer_differently])
def test_a_different_question_starts_again(editor: TestClient, change: Any) -> None:
    course = start(editor)["id"]
    publish(editor, course)
    first, _ = shown(editor, course)
    answer(editor, first, RIGHT)

    draft = edit(editor, course, change)
    number = publish(editor, course)
    second, solved = shown(editor, course)
    assert second != first and not solved
    assert answer(editor, first, RIGHT).status_code == 404
    restarts = editor.get(f"/studio/courses/{course}/versions/{number}").json()["restarts"]
    assert restarts == [question(draft["content"])["id"]]

    # Nor does an old id ever come back, because its answers were about something else.
    edit(editor, course, lambda content: question(content).update(QUESTION))
    publish(editor, course)
    assert shown(editor, course)[0] not in (first, second)


def test_a_change_that_is_sent_back_and_undone_keeps_progress(editor: TestClient) -> None:
    course = start(editor)["id"]
    publish(editor, course)
    first, _ = shown(editor, course)
    answer(editor, first, RIGHT)
    edit(editor, course, swap)
    decide(editor, course, send(editor, course), approve=False, note="It was right.")
    edit(editor, course, swap)
    publish(editor, course)
    assert shown(editor, course) == (first, True)


def test_one_changed_character_can_be_a_different_question(editor: TestClient) -> None:
    def ask(prompt: str, right: str, wrong: str) -> Any:
        choices = [
            {"text": right, "why": "Count.", "correct": True},
            {"text": wrong, "why": "Count.", "correct": False},
        ]
        return lambda content: question(content).update(prompt=prompt, choices=choices)

    course = start(editor)["id"]
    edit(editor, course, ask("What is 2 + 2?", "4", "5"))
    publish(editor, course)
    first, _ = shown(editor, course)
    edit(editor, course, ask("What is 2 + 3?", "5", "6"))
    publish(editor, course)
    assert shown(editor, course)[0] != first


def test_ids_that_another_course_uses_are_refused(editor: TestClient, monkeypatch: Any) -> None:
    monkeypatch.setattr("learning_api.studio.token_hex", lambda size: "0" * 2 * size)
    first = start(editor)["id"]
    publish(editor, first)
    second = start(editor, {**CONTENT, "title": "Other"})["id"]
    number = send(editor, second)
    with pytest.raises(ValueError, match="Another course already uses"):
        decide(editor, second, number)
    assert editor.get(f"/courses/{first}").status_code == 200


def test_a_course_that_is_too_long_leaves_the_draft_as_it_was(editor: TestClient) -> None:
    draft = start(editor)
    course = f"/studio/courses/{draft['id']}"
    content = deepcopy(CONTENT)
    content["lessons"] = [{**deepcopy(LESSON), "body": "x" * 20_000} for _ in range(25)]
    size = len(json.dumps(content, separators=(",", ":")).encode())
    # Just short enough before the ids are added.
    content["lessons"][0]["body"] = "x" * (20_000 - max(0, size - 499_900))
    asked = {"revision": draft["revision"], "content": content}
    assert editor.post(course, json=asked).status_code == 422
    assert editor.get(course).json() == draft


def test_a_reviewer_sees_what_changed(editor: TestClient) -> None:
    content = deepcopy(CONTENT)
    content["lessons"] = [{**deepcopy(LESSON), "title": title} for title in ("One", "Two", "Three")]
    course = start(editor, content)["id"]
    first = publish(editor, course)
    review = editor.get(f"/studio/courses/{course}/versions/{first}").json()
    assert (review["compared_with"], review["changes"]) == (None, [])

    def change(content: dict[str, Any]) -> None:
        one, two, _ = content["lessons"]
        two["body"] = "Start with **them**.\nThen stop."
        content["summary"] = "Sell more."
        content["lessons"] = [two, one, {**deepcopy(LESSON), "title": "Four"}]

    edit(editor, course, change)
    review = editor.get(f"/studio/courses/{course}/versions/{send(editor, course)}").json()
    assert review["compared_with"] == first
    assert [(change["title"], change["kind"]) for change in review["changes"]] == [
        ("The course itself", "changed"),
        ("Two", "changed"),
        ("One", "same"),
        ("Four", "new"),
        ("Three", "removed"),
    ]

    def lines(change: dict[str, Any]) -> list[tuple[str, str]]:
        return [(line["kind"], line["text"]) for line in change["lines"] if line["kind"] != "same"]

    assert lines(review["changes"][0]) == [
        ("removed", "Summary: Sell with AI."),
        ("removed", "Order: One / Two / Three"),
        ("added", "Summary: Sell more."),
        ("added", "Order: Two / One / Four"),
    ]
    assert lines(review["changes"][1]) == [
        ("removed", ""),
        ("removed", "Then ask one question."),
        ("added", "Then stop."),
    ]


def test_a_course_can_be_taken_down_and_come_back(client: TestClient, editor: TestClient) -> None:
    draft = start(editor)
    course = draft["id"]
    publish(editor, course)
    exercise = question(draft["content"])["id"]
    assert not editor.post(f"/studio/courses/{course}/take-down").json()["published"]
    assert client.get(f"/courses/{course}").status_code == 404
    assert course not in [found["id"] for found in client.get("/courses").json()]
    assert answer(editor, exercise, RIGHT).status_code == 404

    publish(editor, course)
    assert client.get(f"/courses/{course}").status_code == 200


def test_a_draft_says_whether_its_changes_were_sent(editor: TestClient) -> None:
    draft = start(editor)
    course = draft["id"]
    address = f"/studio/courses/{course}"
    assert draft["unsent"]

    number = send(editor, course)
    sent = editor.get(address).json()
    assert not sent["unsent"]
    changed = {**sent["content"], "title": "AI for sales teams"}
    sent = save(editor, sent, changed)
    assert sent["unsent"]  # The version that waits is still the old one.

    decide(editor, course, number)
    published = editor.get(address).json()
    assert published["unsent"]
    number = send(editor, course)
    assert not editor.get(address).json()["unsent"]
    decide(editor, course, number, approve=False, note="Shorter.")
    assert editor.get(address).json()["unsent"]  # Sent back, so learners won't get it.

    publish(editor, course)
    assert not editor.get(address).json()["unsent"]
    assert editor.post(f"{address}/take-down").json()["unsent"]


def test_updating_from_files_keeps_published_courses(
    client: TestClient, editor: TestClient, db: Session
) -> None:
    course = start(editor)["id"]
    publish(editor, course)
    before = client.get(f"/courses/{course}").json()
    save_courses(db, read_courses())
    assert client.get(f"/courses/{course}").json() == before
    assert not db.get_one(Course, course).from_files
    assert db.query(Lesson).filter_by(course_id=course).count() == 1


@pytest.mark.parametrize("text", ["\x00", "\ud800", "x" * 301])
def test_text_that_cannot_be_saved_is_refused(editor: TestClient, text: str) -> None:
    assert editor.post("/studio/courses", content=json_title(text)).status_code == 422


def json_title(text: str) -> bytes:
    return json.dumps({"title": text}).encode()


def test_a_course_can_have_any_title(editor: TestClient) -> None:
    for title in ("Vente à distance", "営業", "---"):
        draft = editor.post("/studio/courses", json={"title": title}).json()
        assert draft["content"]["title"] == title
        assert editor.get(f"/studio/courses/{draft['id']}").status_code == 200


def test_what_waits_for_review_is_listed_first(editor: TestClient) -> None:
    waiting = start(editor)["id"]
    send(editor, waiting)
    newer = start(editor)["id"]
    assert [(link["id"], link["waiting"]) for link in editor.get("/studio/courses").json()] == [
        (waiting, 1),
        (newer, None),
    ]


def test_a_missing_course_or_version_is_not_found(editor: TestClient) -> None:
    course = start(editor)["id"]
    assert editor.get("/studio/courses/none").status_code == 404
    assert editor.get(f"/studio/courses/{course}/versions/1").status_code == 404
    assert editor.get(f"/studio/courses/{course}/versions/{2**40}").status_code == 422
    assert decide(editor, course, 1).status_code == 404
    assert decide(editor, "none", 1).status_code == 404
