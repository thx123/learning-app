"""What the workflow of each review has heard. It hears about the versions from before too"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    op.add_column("versions", sa.Column("told", sa.String))


def downgrade() -> None:
    op.drop_column("versions", "told")
