"""Moves a test learner's answers into the past: `python tests/move_back.py <email> <days>`.

The browser tests use it, so that a review is due without waiting for it.
"""

import sys
from datetime import timedelta

from sqlalchemy import select, update

from learning_api.db import engine
from learning_api.models import Attempt, User

email, days = sys.argv[1], float(sys.argv[2])
assert engine.url.database and engine.url.database.endswith("_browser")
with engine.begin() as connection:
    connection.execute(
        update(Attempt)
        .where(Attempt.user_id.in_(select(User.id).where(User.email == email)))
        .values(created_at=Attempt.created_at - timedelta(days))
    )
