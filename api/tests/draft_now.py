"""Does what the drafting workflow would, without Temporal: `python tests/draft_now.py <id>`.

The browser tests use it. worker/tests/test_drafting.py tests the workflow itself, and
scripts/check-drafting.sh both together.
"""

import sys
from uuid import UUID

from sqlalchemy.orm import Session

from learning_api.db import engine
from learning_api.drafting import Drafter
from learning_api.models import Suggestion


def draft(id: UUID) -> None:
    drafter = Drafter(engine)
    with Session(engine) as db:
        round = db.get_one(Suggestion, id).round
    for attempt in (1, 2):
        drafter.write(id, round, attempt)
        if not drafter.check(id, round, attempt):
            break
    drafter.finish(id, round, "")


if __name__ == "__main__":
    assert engine.url.database and engine.url.database.endswith("_browser")
    draft(UUID(sys.argv[1]))
