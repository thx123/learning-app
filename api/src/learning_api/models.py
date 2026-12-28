"""The app's tables. After a change here, add a migration (see README.md)."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, LargeBinary, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), dict[str, Any]: JSONB}


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    email: Mapped[str] = mapped_column(unique=True)  # Always lower case.
    password_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class SignIn(Base):
    """One signed-in browser. Only a hash is kept, so a leaked table lets nobody in."""

    __tablename__ = "sign_ins"

    token_hash: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime]


# sync.py copies the courses in content/ here, and changes no others. What disappears from the files
# becomes inactive instead of being deleted, because learners' answers refer to it.


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    summary: Mapped[str]
    active: Mapped[bool] = mapped_column(server_default=text("true"))
    from_files: Mapped[bool] = mapped_column(server_default=text("false"))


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
