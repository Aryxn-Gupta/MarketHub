"""Complete removal of coupon system and seller_coupons table.

Revision ID: 0019_remove_coupon_system
Revises: 0018_phase4_seller_dashboard
Create Date: 2026-11-23
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0019_remove_coupon_system"
down_revision: Union[str, Sequence[str], None] = "0018_phase4_seller_dashboard"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop all indexes and constraints on seller_coupons, then drop the table
    op.drop_index("ix_seller_coupons_lookup", table_name="seller_coupons")
    op.drop_index("ix_seller_coupons_code", table_name="seller_coupons")
    op.drop_index("ix_seller_coupons_seller_id", table_name="seller_coupons")
    op.drop_index("ix_seller_coupons_id", table_name="seller_coupons")
    op.drop_table("seller_coupons")


def downgrade() -> None:
    # Recreate seller_coupons table and indexes for clean rollback capability
    op.create_table(
        "seller_coupons",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("discount_type", sa.String(length=20), nullable=False),
        sa.Column("discount_value", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("min_order_value", sa.Numeric(precision=10, scale=2), nullable=False, server_default="0.00"),
        sa.Column("max_discount_amount", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("usage_limit", sa.Integer(), nullable=True),
        sa.Column("used_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("seller_id", "code", name="uq_seller_coupon_code"),
    )
    op.create_index("ix_seller_coupons_id", "seller_coupons", ["id"], unique=False)
    op.create_index("ix_seller_coupons_seller_id", "seller_coupons", ["seller_id"], unique=False)
    op.create_index("ix_seller_coupons_code", "seller_coupons", ["code"], unique=False)
    op.create_index("ix_seller_coupons_lookup", "seller_coupons", ["seller_id", "code", "is_active"], unique=False)
