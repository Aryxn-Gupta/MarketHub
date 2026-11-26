"""Add product_demand_events and search_demand_events tables for Phase 3B

Revision ID: 0026_demand_telemetry_events
Revises: 0025_embedding_hash_status
Create Date: 2026-11-25
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "0026_demand_telemetry_events"
down_revision: Union[str, Sequence[str], None] = "0025_embedding_hash_status"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()

    if "product_demand_events" not in tables:
        op.create_table(
            "product_demand_events",
            sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
            sa.Column("product_id", sa.Integer(), nullable=False),
            sa.Column("event_type", sa.String(length=32), nullable=False),
            sa.Column("source", sa.String(length=32), nullable=False),
            sa.Column("anonymous_session_id", sa.String(length=64), nullable=False),
            sa.Column("idempotency_key", sa.String(length=128), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(
                ["product_id"],
                ["products.id"],
                name="fk_product_demand_events_product_id",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_product_demand_events_idempotency_key",
            "product_demand_events",
            ["idempotency_key"],
            unique=True,
        )
        op.create_index(
            "ix_product_demand_events_prod_type_date",
            "product_demand_events",
            ["product_id", "event_type", "created_at"],
        )
        op.create_index(
            "ix_product_demand_events_created_at",
            "product_demand_events",
            ["created_at"],
        )
        op.create_index(
            "ix_product_demand_events_session",
            "product_demand_events",
            ["anonymous_session_id"],
        )
        op.create_index(
            "ix_product_demand_events_product_id",
            "product_demand_events",
            ["product_id"],
        )

    if "search_demand_events" not in tables:
        op.create_table(
            "search_demand_events",
            sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
            sa.Column("query", sa.String(length=255), nullable=False),
            sa.Column("result_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("is_zero_result", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("source", sa.String(length=32), server_default=sa.text("'SEARCH'"), nullable=False),
            sa.Column("anonymous_session_id", sa.String(length=64), nullable=False),
            sa.Column("idempotency_key", sa.String(length=128), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_search_demand_events_idempotency_key",
            "search_demand_events",
            ["idempotency_key"],
            unique=True,
        )
        op.create_index(
            "ix_search_demand_events_query",
            "search_demand_events",
            ["query"],
        )
        op.create_index(
            "ix_search_demand_events_zero_result",
            "search_demand_events",
            ["is_zero_result"],
        )
        op.create_index(
            "ix_search_demand_events_created_at",
            "search_demand_events",
            ["created_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()

    if "search_demand_events" in tables:
        op.drop_table("search_demand_events")

    if "product_demand_events" in tables:
        op.drop_table("product_demand_events")
