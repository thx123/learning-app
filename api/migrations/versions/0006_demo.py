"""Links to try the studio, with a space of its own for each guest"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"

OWNED = ("users", "courses", "drafts")


def upgrade() -> None:
    moment = sa.DateTime(timezone=True)
    random_id = sa.func.gen_random_uuid()
    op.create_table(
        "demo_links",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=random_id),
        sa.Column("code_hash", sa.LargeBinary, nullable=False, unique=True),
        sa.Column("name", sa.String, nullable=False, unique=True),
        sa.Column("most_guests", sa.Integer, nullable=False),
        sa.Column("guests", sa.Integer, nullable=False, server_default=sa.text("0")),
        sa.Column("expires_at", moment, nullable=False),
    )
    op.create_table(
        "spaces",
        sa.Column("id", sa.Uuid, primary_key=True, server_default=random_id),
        sa.Column("link_id", sa.Uuid, sa.ForeignKey("demo_links.id"), nullable=False),
        sa.Column("expires_at", moment, nullable=False),
    )
    op.create_index("ix_spaces_link_id", "spaces", ["link_id"])
    op.create_index("ix_spaces_expires_at", "spaces", ["expires_at"])
    for table in OWNED:
        op.add_column(table, sa.Column("space_id", sa.Uuid, sa.ForeignKey("spaces.id")))
        op.create_index(f"ix_{table}_space_id", table, ["space_id"])


def downgrade() -> None:
    for table in OWNED:
        op.drop_column(table, "space_id")
    op.drop_table("spaces")
    op.drop_table("demo_links")
