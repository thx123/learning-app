"""A clock for each guest, so that a demo can skip to the next review"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.add_column(
        "spaces", sa.Column("ahead", sa.Interval, nullable=False, server_default=sa.text("'0'"))
    )


def downgrade() -> None:
    op.drop_column("spaces", "ahead")
