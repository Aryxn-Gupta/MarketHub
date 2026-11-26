"""Add trending_now_cache table for Phase 3 Trending Now Engine

Revision ID: 0027_trending_now_cache
Revises: 0026_demand_telemetry_events
Create Date: 2026-11-25
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "0027_trending_now_cache"
down_revision: Union[str, Sequence[str], None] = "0026_demand_telemetry_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()

    if "trending_now_cache" not in tables:
        op.create_table(
            "trending_now_cache",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("product_id", sa.Integer(), nullable=False),
            sa.Column("rank", sa.Integer(), nullable=False),
            sa.Column("score", sa.Numeric(precision=8, scale=4), nullable=False, server_default="0.0"),
            sa.Column("classification", sa.String(length=32), nullable=False, server_default="TRENDING_NOW"),
            sa.Column("demand_score", sa.Numeric(precision=8, scale=4), nullable=False, server_default="0.0"),
            sa.Column("growth_rate", sa.Numeric(precision=8, scale=4), nullable=False, server_default="0.0"),
            sa.Column("confidence", sa.Numeric(precision=8, scale=4), nullable=False, server_default="0.0"),
            sa.Column("external_relevance", sa.Numeric(precision=8, scale=4), nullable=False, server_default="0.0"),
            sa.Column("seasonal_relevance", sa.Numeric(precision=8, scale=4), nullable=False, server_default="0.0"),
            sa.Column("trend_reason", sa.Text(), nullable=True),
            sa.Column("metrics_json", sa.Text(), nullable=True),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column(
                "calculation_timestamp",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.ForeignKeyConstraint(
                ["product_id"],
                ["products.id"],
                name="fk_trending_now_cache_product_id",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("version", "product_id", name="uq_trending_now_version_product"),
            sa.UniqueConstraint("version", "rank", name="uq_trending_now_version_rank"),
        )
        op.create_index(
            "ix_trending_now_version_rank",
            "trending_now_cache",
            ["version", "rank"],
        )
        op.create_index(
            "ix_trending_now_classification",
            "trending_now_cache",
            ["classification"],
        )
        op.create_index(
            "ix_trending_now_product_id",
            "trending_now_cache",
            ["product_id"],
        )
        op.create_index(
            "ix_trending_now_version",
            "trending_now_cache",
            ["version"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()

    if "trending_now_cache" in tables:
        op.drop_table("trending_now_cache")
