"""Accounts, courses and answers"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None


def upgrade() -> None:
    new_id = sa.text("gen_random_uuid()")
    now = sa.func.now()
    moment = sa.DateTime(timezone=True)

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=new_id),
        sa.Column("email", sa.String, nullable=False, unique=True),
        sa.Column("password_hash", sa.String, nullable=False),
        sa.Column("created_at", moment, nullable=False, server_default=now),
    )
    op.create_table(
        "sign_ins",
        sa.Column("token_hash", sa.LargeBinary, primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("expires_at", moment, nullable=False),
    )
    op.create_table(
        "courses",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("title", sa.String, nullable=False),
        sa.Column("summary", sa.String, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "lessons",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("course_id", sa.String, sa.ForeignKey("courses.id"), nullable=False, index=True),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("title", sa.String, nullable=False),
        sa.Column("summary", sa.String, nullable=False),
        sa.Column("body", sa.String, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "exercises",
        sa.Column("id", sa.String, primary_key=True),
        sa.Column("lesson_id", sa.String, sa.ForeignKey("lessons.id"), nullable=False, index=True),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("prompt", sa.String, nullable=False),
        sa.Column("spec", JSONB, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "attempts",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=new_id),
        sa.Column(
            "user_id", sa.Uuid, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("exercise_id", sa.String, sa.ForeignKey("exercises.id"), nullable=False),
        sa.Column("answer", JSONB, nullable=False),
        sa.Column("score", sa.Float, nullable=False),
        sa.Column("created_at", moment, nullable=False, server_default=now),
        sa.CheckConstraint("score BETWEEN 0 AND 1", name="attempts_score_range"),
    )
    op.create_index("attempts_user_exercise", "attempts", ["user_id", "exercise_id"])


def downgrade() -> None:
    for table in ("attempts", "exercises", "lessons", "courses", "sign_ins", "users"):
        op.drop_table(table)
