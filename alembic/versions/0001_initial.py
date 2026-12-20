"""Initial Oraculum schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-20

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_id", "users", ["id"], unique=False)
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "readings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.String(), nullable=True),
        sa.Column("domain", sa.String(), nullable=True),
        sa.Column("query", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("additional_info", sa.JSON(), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_readings_id", "readings", ["id"], unique=False)
    op.create_index("ix_readings_user_id", "readings", ["user_id"], unique=False)

    op.create_table(
        "system_metrics",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cpu_usage", sa.Float(), nullable=True),
        sa.Column("ram_usage", sa.Float(), nullable=True),
        sa.Column("active_requests", sa.Integer(), nullable=True),
        sa.Column("error_count", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_system_metrics_id", "system_metrics", ["id"], unique=False)

    op.create_table(
        "tarot_knowledge",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("arcane_type", sa.String(), nullable=True),
        sa.Column("meaning", sa.Text(), nullable=False),
        sa.Column("keywords", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tarot_knowledge_id", "tarot_knowledge", ["id"], unique=False)
    op.create_index("ix_tarot_knowledge_name", "tarot_knowledge", ["name"], unique=True)

    op.create_table(
        "astrology_knowledge",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("category", sa.String(), nullable=True),
        sa.Column("element", sa.String(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_astrology_knowledge_id", "astrology_knowledge", ["id"], unique=False)
    op.create_index("ix_astrology_knowledge_name", "astrology_knowledge", ["name"], unique=True)

    op.create_table(
        "numerology_knowledge",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("vibration", sa.String(), nullable=True),
        sa.Column("meaning", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_numerology_knowledge_id", "numerology_knowledge", ["id"], unique=False)
    op.create_index(
        "ix_numerology_knowledge_number",
        "numerology_knowledge",
        ["number"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_numerology_knowledge_number", table_name="numerology_knowledge")
    op.drop_index("ix_numerology_knowledge_id", table_name="numerology_knowledge")
    op.drop_table("numerology_knowledge")
    op.drop_index("ix_astrology_knowledge_name", table_name="astrology_knowledge")
    op.drop_index("ix_astrology_knowledge_id", table_name="astrology_knowledge")
    op.drop_table("astrology_knowledge")
    op.drop_index("ix_tarot_knowledge_name", table_name="tarot_knowledge")
    op.drop_index("ix_tarot_knowledge_id", table_name="tarot_knowledge")
    op.drop_table("tarot_knowledge")
    op.drop_index("ix_system_metrics_id", table_name="system_metrics")
    op.drop_table("system_metrics")
    op.drop_index("ix_readings_user_id", table_name="readings")
    op.drop_index("ix_readings_id", table_name="readings")
    op.drop_table("readings")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
