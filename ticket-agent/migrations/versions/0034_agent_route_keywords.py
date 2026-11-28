"""Supervisor 路由词表：支持在线维护，新增关键词不再改代码发版

Revision ID: 0034
Revises: 0033
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0034"
down_revision: str | None = "0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_route_keywords",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("domain", sa.String(32), nullable=False),
        sa.Column("keyword", sa.String(64), nullable=False),
        sa.Column(
            "enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("domain", "keyword", name="uq_agent_route_keywords"),
    )
    op.create_index("ix_agent_route_keywords_domain", "agent_route_keywords", ["domain"])


def downgrade() -> None:
    op.drop_index("ix_agent_route_keywords_domain", table_name="agent_route_keywords")
    op.drop_table("agent_route_keywords")
