"""Agent 回答反馈：记录“有用/没用”与问题排查上下文

Revision ID: 0033
Revises: 0032
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0033"
down_revision: str | None = "0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_feedback",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("session_id", sa.String(64), nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("question", sa.Text(), nullable=True),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("agent_name", sa.String(64), nullable=True),
        sa.Column("tool_name", sa.String(64), nullable=True),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("reason", sa.String(32), nullable=True),
        sa.Column("comment", sa.String(500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("rating IN (-1, 1)", name="ck_agent_feedback_rating"),
    )
    op.create_index("ix_agent_feedback_session", "agent_feedback", ["session_id"])
    op.create_index("ix_agent_feedback_created", "agent_feedback", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_agent_feedback_created", table_name="agent_feedback")
    op.drop_index("ix_agent_feedback_session", table_name="agent_feedback")
    op.drop_table("agent_feedback")
