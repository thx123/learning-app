"""Lessons that AI drafts from a source, and what the AI cost"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    now = sa.func.now()
    moment = sa.DateTime(timezone=True)
    random_id = sa.func.gen_random_uuid()
    empty = sa.text("''")

    op.create_table(
        "suggestions",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=random_id),
        sa.Column("course_id", sa.String, sa.ForeignKey("drafts.course_id"), nullable=False),
        sa.Column("source", sa.String, nullable=False),
        sa.Column("audience", sa.String, nullable=False),
        sa.Column("sample", sa.String),
        sa.Column("state", sa.String, nullable=False, server_default=sa.text("'waiting'")),
        sa.Column("round", sa.Integer, nullable=False, server_default=sa.text("1")),
        sa.Column("note", sa.String, nullable=False, server_default=empty),
        sa.Column("problem", sa.String, nullable=False, server_default=empty),
        sa.Column("lesson", JSONB),
        sa.Column("flags", JSONB),
        sa.Column("steps", JSONB, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("changes", sa.Integer, nullable=False, server_default=sa.text("1")),
        sa.Column("told", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("created_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", moment, nullable=False, server_default=now),
        sa.CheckConstraint(
            "state IN ('waiting', 'working', 'ready', 'failed', 'added', 'discarded')",
            name="suggestions_state",
        ),
    )
    op.create_index("ix_suggestions_course_id", "suggestions", ["course_id"])
    op.create_table(
        "ai_calls",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=random_id),
        sa.Column("suggestion_id", sa.Uuid, sa.ForeignKey("suggestions.id", ondelete="SET NULL")),
        sa.Column("step", sa.String, nullable=False),
        sa.Column("cost", sa.Numeric(10, 6), nullable=False),
        sa.Column("is_open", sa.Boolean, nullable=False),
        sa.Column("reply", JSONB),
        sa.Column("created_at", moment, nullable=False, server_default=now),
    )
    op.create_index("ix_ai_calls_suggestion_id", "ai_calls", ["suggestion_id"])
    op.create_index("ix_ai_calls_created_at", "ai_calls", ["created_at"])


def downgrade() -> None:
    op.drop_table("ai_calls")
    op.drop_table("suggestions")
