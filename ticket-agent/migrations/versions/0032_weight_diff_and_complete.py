"""派车单补磅差字段与完成回填

Revision ID: 0032
Revises: 0031
Create Date: 2026-11-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0032"
down_revision: str | None = "0031"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "car_applications",
        sa.Column("load_weight", sa.Numeric(8, 2), nullable=True),
    )
    op.add_column(
        "car_applications",
        sa.Column("unload_weight", sa.Numeric(8, 2), nullable=True),
    )
    op.add_column(
        "car_applications",
        sa.Column("weight_diff", sa.Numeric(8, 2), nullable=False, server_default="0"),
    )
    op.add_column(
        "car_applications",
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("car_applications", "completed_at")
    op.drop_column("car_applications", "weight_diff")
    op.drop_column("car_applications", "unload_weight")
    op.drop_column("car_applications", "load_weight")
