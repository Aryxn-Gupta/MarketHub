"""Create seller_offers table for seller-managed promotional pricing.

Revision ID: 0021_seller_offers
Revises: 0020_homepage_rankings_cache
Create Date: 2026-11-23
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0021_seller_offers"
down_revision: Union[str, Sequence[str], None] = "0020_homepage_rankings_cache"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "seller_offers",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("variant_id", sa.Integer(), sa.ForeignKey("product_variants.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(length=150), nullable=True),
        sa.Column("discount_type", sa.String(length=20), nullable=False, server_default="FIXED_PRICE"),
        sa.Column("discount_value", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("offer_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("original_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="DRAFT"),
        sa.Column("rejection_reason", sa.String(length=500), nullable=True),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_seller_offers_id", "seller_offers", ["id"], unique=False)
    op.create_index("ix_seller_offers_seller_id", "seller_offers", ["seller_id"], unique=False)
    op.create_index("ix_seller_offers_product_id", "seller_offers", ["product_id"], unique=False)
    op.create_index("ix_seller_offers_variant_id", "seller_offers", ["variant_id"], unique=False)
    op.create_index("ix_seller_offers_status", "seller_offers", ["status"], unique=False)
    op.create_index("ix_seller_offers_seller_status", "seller_offers", ["seller_id", "status"], unique=False)
    op.create_index("ix_seller_offers_product_status", "seller_offers", ["product_id", "status"], unique=False)
    op.create_index("ix_seller_offers_variant_status", "seller_offers", ["variant_id", "status"], unique=False)
    op.create_index("ix_seller_offers_validity", "seller_offers", ["start_date", "end_date"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_seller_offers_validity", table_name="seller_offers")
    op.drop_index("ix_seller_offers_variant_status", table_name="seller_offers")
    op.drop_index("ix_seller_offers_product_status", table_name="seller_offers")
    op.drop_index("ix_seller_offers_seller_status", table_name="seller_offers")
    op.drop_index("ix_seller_offers_status", table_name="seller_offers")
    op.drop_index("ix_seller_offers_variant_id", table_name="seller_offers")
    op.drop_index("ix_seller_offers_product_id", table_name="seller_offers")
    op.drop_index("ix_seller_offers_seller_id", table_name="seller_offers")
    op.drop_index("ix_seller_offers_id", table_name="seller_offers")
    op.drop_table("seller_offers")
