import os
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

LOCAL = "postgresql+psycopg://learning:learning@127.0.0.1:5433/learning_app"

engine = create_engine(
    os.environ.get("DATABASE_URL", LOCAL),
    pool_pre_ping=True,
    hide_parameters=True,  # Errors go to the log, and must not take people's texts there.
)


def open_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


Db = Annotated[Session, Depends(open_session)]
