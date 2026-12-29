from datetime import UTC, datetime, timedelta

from conftest import PASSWORD
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from learning_api.models import SignIn, User

ADA = {"email": "ada@example.com", "password": PASSWORD}


def test_a_learner_signs_up_and_out_and_in_again(client: TestClient, learner: TestClient) -> None:
    assert learner.get("/me").json() == {
        "email": "ada@example.com",
        "editor": False,
        "guest_until": None,
    }
    assert learner.post("/sign-out").status_code == 204
    assert learner.get("/me").status_code == 401

    token = client.post("/sign-in", json=ADA).json()["token"]
    me = client.get("/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json() == {"email": "ada@example.com", "editor": False, "guest_until": None}


def test_the_email_ignores_case_and_spaces(client: TestClient, learner: TestClient) -> None:
    typed = {**ADA, "email": " Ada@Example.com "}
    assert client.post("/sign-in", json=typed).status_code == 200
    assert client.post("/sign-up", json=typed).status_code == 409


def test_a_wrong_password_and_an_unknown_email_look_the_same(
    client: TestClient, learner: TestClient
) -> None:
    wrong = client.post("/sign-in", json={**ADA, "password": "not the password"})
    unknown = client.post("/sign-in", json={**ADA, "email": "bob@example.com"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_bad_details_are_refused(client: TestClient) -> None:
    for change in ({"email": "ada"}, {"password": "short"}, {"password": "x" * 129}):
        assert client.post("/sign-up", json={**ADA, **change}).status_code == 422


def test_a_sign_in_expires(learner: TestClient, db: Session) -> None:
    db.execute(update(SignIn).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    db.commit()
    assert learner.get("/me").status_code == 401


def test_neither_the_password_nor_the_token_is_stored(learner: TestClient, db: Session) -> None:
    token = learner.headers["Authorization"].removeprefix("Bearer ")
    assert PASSWORD not in db.scalars(select(User.password_hash)).one()
    assert token.encode() not in db.scalars(select(SignIn.token_hash)).one()
