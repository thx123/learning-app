import os
from collections.abc import Iterator
from pathlib import Path

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://learning:learning@127.0.0.1:5433/learning_app_test",
)

os.environ.pop("AI", None)  # Never ask a real AI.
os.environ.pop("DEMO_ONLY", None)

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from learning_api.db import engine
from learning_api.editors import set_editor
from learning_api.main import app
from learning_api.sync import read_courses, save_courses

PASSWORD = "correct horse battery"


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(Path(__file__).parents[1] / "alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def tables(alembic_config: Config) -> None:
    # The tests empty the database, so make sure it isn't one that holds real learners.
    assert engine.url.database and engine.url.database.endswith("_test")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")


@pytest.fixture
def db(tables: None) -> Iterator[Session]:
    with Session(engine) as session:
        session.execute(text("TRUNCATE users, courses, drafts, ai_calls, demo_links CASCADE"))
        session.commit()
        save_courses(session, read_courses())
        yield session


@pytest.fixture
def client(db: Session) -> TestClient:
    return TestClient(app)


@pytest.fixture
def learner(client: TestClient) -> TestClient:
    """A browser that is signed in."""
    token = client.post("/sign-up", json={"email": "ada@example.com", "password": PASSWORD})
    return TestClient(app, headers={"Authorization": f"Bearer {token.json()['token']}"})


@pytest.fixture
def editor(learner: TestClient, db: Session) -> TestClient:
    assert set_editor(db, "Ada@example.com", True)
    return learner
