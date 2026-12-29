"""Editors, and the courses that they write in the app"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    now = sa.func.now()
    moment = sa.DateTime(timezone=True)

    op.add_column(
        "users", sa.Column("editor", sa.Boolean, nullable=False, server_default=sa.false())
    )
    op.create_table(
        "drafts",
        sa.Column("course_id", sa.String, primary_key=True),
        sa.Column("content", JSONB, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", moment, nullable=False, server_default=now),
        sa.Column("updated_at", moment, nullable=False, server_default=now),
    )
    op.create_table(
        "versions",
        sa.Column("course_id", sa.String, sa.ForeignKey("drafts.course_id"), primary_key=True),
        sa.Column("number", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("content", JSONB, nullable=False),
        sa.Column("editions", JSONB, nullable=False),
        sa.Column("state", sa.String, nullable=False, server_default=sa.text("'waiting'")),
        sa.Column("sent_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("sent_at", moment, nullable=False, server_default=now),
        sa.Column("decided_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("decided_at", moment),
        sa.Column("note", sa.String, nullable=False, server_default=sa.text("''")),
        sa.CheckConstraint(
            "state IN ('waiting', 'approved', 'returned', 'replaced')", name="versions_state"
        ),
    )
    op.create_index(
        "versions_one_waiting",
        "versions",
        ["course_id"],
        unique=True,
        postgresql_where=sa.text("state = 'waiting'"),
    )


def downgrade() -> None:
    op.drop_table("versions")
    op.drop_table("drafts")
    op.drop_column("users", "editor")
