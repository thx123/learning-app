"""Answers that the learner's workflow hasn't heard about yet"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table(
        "outbox",
        sa.Column(
            "attempt_id",
            sa.Uuid,
            sa.ForeignKey("attempts.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    # Answers from before the workflow was connected need reviews too.
    op.execute("INSERT INTO outbox (attempt_id) SELECT id FROM attempts")


def downgrade() -> None:
    op.drop_table("outbox")
