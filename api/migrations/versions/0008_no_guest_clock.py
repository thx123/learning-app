"""No clock for each guest, because a demo ends once every question is solved"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade() -> None:
    op.drop_column("spaces", "ahead")


def downgrade() -> None:
    op.add_column(
        "spaces", sa.Column("ahead", sa.Interval, nullable=False, server_default=sa.text("'0'"))
    )
