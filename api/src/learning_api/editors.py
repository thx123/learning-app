"""Says who may write and approve courses: `python -m learning_api.editors add ada@example.com`.

There is no page for this on purpose, so that nobody can make themselves an editor from the web.
"""

import argparse

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .db import engine
from .models import User


def set_editor(db: Session, email: str, editor: bool) -> bool:
    """False if there is no such account."""
    found = db.scalar(
        update(User)
        .where(User.email == email.strip().lower())
        .values(editor=editor)
        .returning(User.id)
    )
    db.commit()
    return found is not None


def main() -> None:
    parser = argparse.ArgumentParser(description="Says who may write and approve courses.")
    parser.add_argument("action", choices=["add", "remove", "list"])
    parser.add_argument("email", nargs="?")
    asked = parser.parse_args()
    with Session(engine) as db:
        if asked.action == "list":
            print("\n".join(db.scalars(select(User.email).where(User.editor).order_by(User.email))))
        elif not asked.email:
            parser.error("Which email?")
        elif not set_editor(db, asked.email, asked.action == "add"):
            parser.exit(1, "There is no account with this email. Create it in the app first.\n")


if __name__ == "__main__":
    main()
