"""Record stop_times COPY metrics on GTFS imports."""

import sqlalchemy as sa
from alembic import op


revision = "61b4f7c0e8a2"
down_revision = "d8b405175d0e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("gtfs_imports", sa.Column("stop_times_rows", sa.BigInteger(), nullable=True))
    op.add_column(
        "gtfs_imports",
        sa.Column("stop_times_copy_seconds", sa.Double(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("gtfs_imports", "stop_times_copy_seconds")
    op.drop_column("gtfs_imports", "stop_times_rows")
