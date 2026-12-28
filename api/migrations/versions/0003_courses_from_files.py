"""Which courses come from files, so that updating them leaves all others alone"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.add_column(
        "courses",
        sa.Column("from_files", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    # Until now, there was no other way to add a course.
    op.execute("UPDATE courses SET from_files = true")


def downgrade() -> None:
    op.drop_column("courses", "from_files")
