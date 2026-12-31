"""Links that let people try the studio without an account: `python -m learning_api.demo`.

    add "Harbor Lane" --days 30 --guests 50    makes a link, and shows it once
    list                                       shows the links and how many guests came
    stop "Harbor Lane"                         lets nobody new in, and ends its guests' spaces

Each person who starts gets a space of their own, with a course to try things on. forward.py deletes
a space when its time is over.
"""

import argparse
import json
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.orm import Session

from .accounts import Token, fingerprint, start_sign_in
from .db import Db, engine
from .models import (
    AiCall,
    Attempt,
    Course,
    DemoLink,
    Draft,
    Exercise,
    Lesson,
    SignIn,
    Space,
    Suggestion,
    User,
    Version,
)
from .studio import Content, Decision, Send, decide, new_id, send_for_review, set_ids

STAY = timedelta(days=7)
FIRST_COURSE = Path(__file__).parent / "samples" / "course" / "open-source-at-work.json"

router = APIRouter(prefix="/demo", tags=["demo"])


class DemoOut(BaseModel):
    is_open: bool  # False once it is full or over
    days: int  # how long a guest's space stays


class Started(BaseModel):
    token: Token
    course_id: str


def is_open(link: DemoLink) -> bool:
    return link.guests < link.most_guests and link.expires_at > datetime.now(UTC)


def find_link(db: Session, code: str, lock: bool = False) -> DemoLink:
    asked = select(DemoLink).where(DemoLink.code_hash == fingerprint(code))
    link = db.scalar(asked.with_for_update() if lock else asked)
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such link.")
    return link


@router.get("/{code}")
def read_link(code: str, db: Db) -> DemoOut:
    """Only looks, because a chat app that shows a preview of the link opens it too."""
    return DemoOut(is_open=is_open(find_link(db, code)), days=STAY.days)


@router.post("/{code}/start", status_code=status.HTTP_201_CREATED)
def start(code: str, db: Db) -> Started:
    link = find_link(db, code, lock=True)  # So that two can't take the last place.
    if not is_open(link):
        raise HTTPException(status.HTTP_409_CONFLICT, "This link has ended.")
    link.guests += 1
    space = Space(link_id=link.id, expires_at=datetime.now(UTC) + STAY)
    db.add(space)
    db.flush()
    # Not an address, so nobody can sign in or sign up as a guest.
    name = f"Guest {secrets.token_hex(4)}"
    guest = User(email=name, password_hash="none", editor=True, space_id=space.id)
    db.add(guest)
    db.flush()
    token = start_sign_in(db, guest, until=space.expires_at)
    return Started(token=token, course_id=add_first_course(db, guest))


def add_first_course(db: Session, guest: User) -> str:
    """Published for this guest alone, so that their first change can be compared with something."""
    content = Content.model_validate(json.loads(FIRST_COURSE.read_text()))
    set_ids(content, Content(title="", summary="", lessons=[]))
    draft = Draft(
        course_id=new_id(content.title), content=content.model_dump(), space_id=guest.space_id
    )
    db.add(draft)
    db.commit()
    version = send_for_review(draft.course_id, Send(revision=1), db, guest)
    decide(draft.course_id, version.number, Decision(approve=True), db, guest)
    return draft.course_id


def clean_up(db: Session) -> None:
    """Ends the workflows of spaces that are over. Once those have heard it, deletes the spaces."""
    over = select(Space.id).where(Space.expires_at <= func.now())
    drafts = select(Draft.course_id).where(Draft.space_id.in_(over))
    db.execute(
        update(Suggestion)
        .where(Suggestion.course_id.in_(drafts), Suggestion.state.not_in(["added", "discarded"]))
        .values(state="discarded", changes=Suggestion.changes + 1)
    )
    db.execute(
        update(Version)
        .where(Version.course_id.in_(drafts), Version.state == "waiting")
        .values(state="replaced")  # So that the review's workflow ends. The version goes anyway.
    )
    db.commit()

    untold_draft = exists().where(
        Draft.space_id == Space.id,
        Suggestion.course_id == Draft.course_id,
        Suggestion.told < Suggestion.changes,
    )
    untold_review = exists().where(
        Draft.space_id == Space.id,
        Version.course_id == Draft.course_id,
        # Also if it is null: the workflow can start just before a crash, and `told` isn't saved.
        Version.told.is_distinct_from(Version.state),
    )
    for space in db.scalars(over.where(~untold_draft, ~untold_review)).all():
        remove(db, space)
        db.commit()


def remove(db: Session, space: object) -> None:
    guests = select(User.id).where(User.space_id == space)
    drafts = select(Draft.course_id).where(Draft.space_id == space)
    suggestions = select(Suggestion.id).where(Suggestion.course_id.in_(drafts))
    courses = select(Course.id).where(Course.space_id == space)
    lessons = select(Lesson.id).where(Lesson.course_id.in_(courses))
    # What the calls cost still counts this month. What they said goes.
    db.execute(update(AiCall).where(AiCall.suggestion_id.in_(suggestions)).values(reply=None))
    for old in (
        delete(Suggestion).where(Suggestion.course_id.in_(drafts)),
        delete(Version).where(Version.course_id.in_(drafts)),
        delete(Draft).where(Draft.space_id == space),
        delete(Attempt).where(Attempt.user_id.in_(guests)),
        delete(Exercise).where(Exercise.lesson_id.in_(lessons)),
        delete(Lesson).where(Lesson.course_id.in_(courses)),
        delete(Course).where(Course.space_id == space),
        delete(SignIn).where(SignIn.user_id.in_(guests)),
        delete(User).where(User.space_id == space),
        delete(Space).where(Space.id == space),
    ):
        db.execute(old.execution_options(synchronize_session=False))


def add_link(db: Session, name: str, days: int, guests: int) -> str:
    code = secrets.token_urlsafe(16)
    until = datetime.now(UTC) + timedelta(days=days)
    db.add(DemoLink(code_hash=fingerprint(code), name=name, most_guests=guests, expires_at=until))
    db.commit()
    return code


def stop_link(db: Session, name: str) -> bool:
    """False if there is no such link."""
    link = db.scalar(select(DemoLink).where(DemoLink.name == name).with_for_update())
    if link is None:
        return False
    now = datetime.now(UTC)
    link.expires_at = min(link.expires_at, now)
    db.execute(
        update(Space).where(Space.link_id == link.id, Space.expires_at > now).values(expires_at=now)
    )
    guests = select(User.id).join(Space).where(Space.link_id == link.id)
    db.execute(delete(SignIn).where(SignIn.user_id.in_(guests)))
    db.commit()
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Links that let people try the studio.")
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="make a link")
    add.add_argument("name", help="who it is for; only you see it")
    add.add_argument("--days", type=int, default=30, help="how long it lets people in")
    add.add_argument("--guests", type=int, default=50, help="how many people it lets in")
    commands.add_parser("list", help="show the links")
    commands.add_parser("stop", help="end a link and its guests' spaces").add_argument("name")
    asked = parser.parse_args()
    with Session(engine) as db:
        if asked.command == "add":
            if db.scalar(select(DemoLink.id).where(DemoLink.name == asked.name)):
                parser.exit(1, "There is already a link with this name.\n")
            code = add_link(db, asked.name, asked.days, asked.guests)
            print(f"{os.environ.get('APP_URL', 'http://localhost:3000')}/try/{code}/")
            print("Copy it now: only a hash of it is kept.")
        elif asked.command == "list":
            for link in db.scalars(select(DemoLink).order_by(DemoLink.expires_at)):
                state = f"until {link.expires_at:%Y-%m-%d}" if is_open(link) else "ended"
                print(f"{link.name}: {link.guests} of {link.most_guests} guests, {state}")
        elif not stop_link(db, asked.name):
            parser.exit(1, "There is no link with this name.\n")


if __name__ == "__main__":
    main()
