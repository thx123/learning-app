"""The app's tables. After a change here, add a migration (see README.md)."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    Numeric,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {
        datetime: DateTime(timezone=True),
        dict[str, Any]: JSONB(none_as_null=True),
        list[Any]: JSONB(none_as_null=True),
    }


class DemoLink(Base):
    """A link that lets people try the studio without an account. Only a hash of its code is kept.
    The command in demo.py makes and stops these."""

    __tablename__ = "demo_links"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    code_hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    name: Mapped[str] = mapped_column(unique=True)  # who it was sent to
    most_guests: Mapped[int]
    guests: Mapped[int] = mapped_column(server_default=text("0"))  # so far
    expires_at: Mapped[datetime]  # Nobody new after this. Who came before keeps their days.


class Space(Base):
    """Everything that belongs to one guest. Nobody else sees it, and demo.py deletes it later."""

    __tablename__ = "spaces"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    link_id: Mapped[UUID] = mapped_column(ForeignKey("demo_links.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(index=True)
    # How far the guest skipped into the future, to see a review without waiting for it. Only their
    # answers and reviews follow this clock.
    ahead: Mapped[timedelta] = mapped_column(server_default=text("'0'"))


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    # Always lower case. A guest has a name here, such as "Guest 3f9c21", that isn't an address.
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    space_id: Mapped[UUID | None] = mapped_column(ForeignKey("spaces.id"), index=True)  # A guest's.
    # May write and approve courses. Only the command in editors.py changes this.
    editor: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class SignIn(Base):
    """One signed-in browser. Only a hash is kept, so a leaked table lets nobody in."""

    __tablename__ = "sign_ins"

    token_hash: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime]


# What learners see. sync.py copies the courses in content/ here, and studio.py copies the approved
# versions of courses written in the app. What disappears from a course becomes inactive instead of
# being deleted, because learners' answers refer to it.


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    summary: Mapped[str]
    active: Mapped[bool] = mapped_column(server_default=text("true"))
    from_files: Mapped[bool] = mapped_column(server_default=text("false"))
    # Only this guest sees the course. None: everyone does.
    space_id: Mapped[UUID | None] = mapped_column(ForeignKey("spaces.id"), index=True)


class Lesson(Base):
    __tablename__ = "lessons"

    id: Mapped[str] = mapped_column(primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id"), index=True)
    position: Mapped[int]
    title: Mapped[str]
    summary: Mapped[str]
    body: Mapped[str]  # Markdown
    active: Mapped[bool] = mapped_column(server_default=text("true"))

    exercises: Mapped[list[Exercise]] = relationship(
        primaryjoin="and_(Lesson.id == Exercise.lesson_id, Exercise.active)",
        order_by="Exercise.position",
        viewonly=True,
    )


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[str] = mapped_column(primary_key=True)
    lesson_id: Mapped[str] = mapped_column(ForeignKey("lessons.id"), index=True)
    position: Mapped[int]
    prompt: Mapped[str]
    spec: Mapped[dict[str, Any]]  # {"choices": [{"text", "why", "correct"}]}
    active: Mapped[bool] = mapped_column(server_default=text("true"))


# Courses written in the app. Learners never see these: approving a version copies it to the tables
# above.


class Draft(Base):
    """A course that is being written. It may be unfinished."""

    __tablename__ = "drafts"

    course_id: Mapped[str] = mapped_column(primary_key=True)  # courses.id, once it is published
    # Only this guest can open it. None: only editors who aren't guests can.
    space_id: Mapped[UUID | None] = mapped_column(ForeignKey("spaces.id"), index=True)
    content: Mapped[dict[str, Any]]  # studio.py's Content
    revision: Mapped[int] = mapped_column(server_default=text("1"))  # Grows with each change.
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Version(Base):
    """A draft as it was sent for review. Its content never changes, so what an editor approved is
    exactly what learners get."""

    __tablename__ = "versions"
    __table_args__ = (
        CheckConstraint(
            "state IN ('waiting', 'approved', 'returned', 'replaced')", name="versions_state"
        ),
        Index(
            "versions_one_waiting",
            "course_id",
            unique=True,
            postgresql_where=text("state = 'waiting'"),
        ),
    )

    course_id: Mapped[str] = mapped_column(ForeignKey("drafts.course_id"), primary_key=True)
    number: Mapped[int] = mapped_column(primary_key=True)
    content: Mapped[dict[str, Any]]
    # For each question's id, how many times it has become a different question. See studio.py.
    editions: Mapped[dict[str, Any]]
    state: Mapped[str] = mapped_column(server_default=text("'waiting'"))
    sent_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    sent_at: Mapped[datetime] = mapped_column(server_default=func.now())
    decided_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None]
    note: Mapped[str] = mapped_column(server_default=text("''"))  # What the author should change.


class Suggestion(Base):
    """A lesson that AI drafts from a source, for an editor to take over or not. See drafting.py."""

    __tablename__ = "suggestions"
    __table_args__ = (
        CheckConstraint(
            "state IN ('waiting', 'working', 'ready', 'failed', 'added', 'discarded')",
            name="suggestions_state",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    course_id: Mapped[str] = mapped_column(ForeignKey("drafts.course_id"), index=True)
    source: Mapped[str]
    audience: Mapped[str]
    # Which of samples/ this is, if the AI's answers were prepared instead of asked for.
    sample: Mapped[str | None]
    state: Mapped[str] = mapped_column(server_default=text("'waiting'"))
    round: Mapped[int] = mapped_column(server_default=text("1"))  # Grows with each new request.
    note: Mapped[str] = mapped_column(server_default=text("''"))  # What this round should change.
    problem: Mapped[str] = mapped_column(server_default=text("''"))  # Why the round failed.
    # drafting.py's Written, and its Flags once they are known.
    lesson: Mapped[dict[str, Any] | None]
    flags: Mapped[list[Any] | None]
    steps: Mapped[list[Any]] = mapped_column(server_default=text("'[]'"))  # What happened so far.
    # The workflow has news to hear while `told` is less than `changes`.
    changes: Mapped[int] = mapped_column(server_default=text("1"))
    told: Mapped[int] = mapped_column(server_default=text("0"))
    created_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AiCall(Base):
    """What was asked of the AI, and what it cost. Rows stay when a suggestion goes, because the
    monthly limit counts them."""

    __tablename__ = "ai_calls"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    suggestion_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("suggestions.id", ondelete="SET NULL"), index=True
    )
    step: Mapped[str]  # such as "1.2 write": the second attempt of the first round
    cost: Mapped[Decimal] = mapped_column(
        Numeric(10, 6)
    )  # dollars; the most it can be, until known
    is_open: Mapped[bool]  # Still waiting for the answer, unless the process died.
    reply: Mapped[dict[str, Any] | None]  # Kept, so that a step that runs again isn't paid twice.
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class Attempt(Base):
    """What a learner answered. Rows are only ever added: later steps work out mastery from them."""

    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 1", name="attempts_score_range"),
        Index("attempts_user_exercise", "user_id", "exercise_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    exercise_id: Mapped[str] = mapped_column(ForeignKey("exercises.id"))
    # The chosen text, because the choices can be edited or reordered later.
    answer: Mapped[dict[str, Any]]
    score: Mapped[float]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Outbox(Base):
    """An answer that the learner's workflow hasn't heard about yet. forward.py removes it."""

    __tablename__ = "outbox"

    attempt_id: Mapped[UUID] = mapped_column(
        ForeignKey("attempts.id", ondelete="CASCADE"), primary_key=True
    )
