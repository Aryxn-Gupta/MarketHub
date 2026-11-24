"""Create homepage_rankings_cache table for precomputed section rankings.

Revision ID: 0020_homepage_rankings_cache
Revises: 0019_remove_coupon_system
Create Date: 2026-11-23
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0020_homepage_rankings_cache"
down_revision: Union[str, Sequence[str], None] = "0019_remove_coupon_system"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "homepage_rankings_cache",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("section_key", sa.String(length=50), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=12, scale=4), nullable=False, server_default="0.0000"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("calculation_timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.UniqueConstraint("section_key", "version", "product_id", name="uq_homepage_rankings_section_version_product"),
        sa.UniqueConstraint("section_key", "version", "rank", name="uq_homepage_rankings_section_version_rank"),
    )
    op.create_index("ix_homepage_rankings_lookup", "homepage_rankings_cache", ["section_key", "rank"], unique=False)
    op.create_index("ix_homepage_rankings_version", "homepage_rankings_cache", ["section_key", "version"], unique=False)
    op.create_index("ix_homepage_rankings_product_id", "homepage_rankings_cache", ["product_id"], unique=False)
    op.create_index("ix_homepage_rankings_section_key", "homepage_rankings_cache", ["section_key"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_homepage_rankings_section_key", table_name="homepage_rankings_cache")
    op.drop_index("ix_homepage_rankings_product_id", table_name="homepage_rankings_cache")
    op.drop_index("ix_homepage_rankings_version", table_name="homepage_rankings_cache")
    op.drop_index("ix_homepage_rankings_lookup", table_name="homepage_rankings_cache")
    op.drop_table("homepage_rankings_cache")
