"""Add cost_price to products/variants and create seller_notifications, seller_coupons, seller_audit_logs tables.

Revision ID: 0018_phase4_seller_dashboard
Revises: 0017_user_profile_and_settings
Create Date: 2026-11-17
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision: str = "0018_phase4_seller_dashboard"
down_revision: Union[str, Sequence[str], None] = "0017_user_profile_and_settings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add cost_price to products and product_variants
    op.add_column("products", sa.Column("cost_price", sa.Numeric(10, 2), nullable=True))
    op.add_column("product_variants", sa.Column("cost_price", sa.Numeric(10, 2), nullable=True))

    # 2. Create seller_notifications table
    op.create_table(
        "seller_notifications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("link", sa.String(length=500), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_seller_notifications_id", "seller_notifications", ["id"])
    op.create_index("ix_seller_notifications_seller_id", "seller_notifications", ["seller_id"])
    op.create_index("ix_seller_notifications_category", "seller_notifications", ["category"])
    op.create_index("ix_seller_notifications_is_read", "seller_notifications", ["is_read"])
    op.create_index("ix_seller_notifications_created_at", "seller_notifications", ["created_at"])

    # 3. Create seller_coupons table
    op.create_table(
        "seller_coupons",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("discount_type", sa.String(length=20), nullable=False),
        sa.Column("discount_value", sa.Numeric(10, 2), nullable=False),
        sa.Column("min_order_value", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
        sa.Column("max_discount_amount", sa.Numeric(10, 2), nullable=True),
        sa.Column("usage_limit", sa.Integer(), nullable=True),
        sa.Column("used_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("seller_id", "code", name="uq_seller_coupon_code"),
    )
    op.create_index("ix_seller_coupons_id", "seller_coupons", ["id"])
    op.create_index("ix_seller_coupons_seller_id", "seller_coupons", ["seller_id"])
    op.create_index("ix_seller_coupons_code", "seller_coupons", ["code"])
    op.create_index("ix_seller_coupons_lookup", "seller_coupons", ["seller_id", "code", "is_active"])

    # 4. Create seller_audit_logs table
    op.create_table(
        "seller_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=True),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("entity_name", sa.String(length=200), nullable=True),
        sa.Column("previous_values", JSONB().with_variant(sa.JSON(), "sqlite"), nullable=True),
        sa.Column("new_values", JSONB().with_variant(sa.JSON(), "sqlite"), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="SUCCESS"),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("ip_address", sa.String(length=50), nullable=True),
        sa.Column("user_agent", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_seller_audit_logs_id", "seller_audit_logs", ["id"])
    op.create_index("ix_seller_audit_logs_seller_id", "seller_audit_logs", ["seller_id"])
    op.create_index("ix_seller_audit_logs_category", "seller_audit_logs", ["category"])
    op.create_index("ix_seller_audit_logs_action", "seller_audit_logs", ["action"])
    op.create_index("ix_seller_audit_logs_entity_id", "seller_audit_logs", ["entity_id"])
    op.create_index("ix_seller_audit_logs_created_at", "seller_audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("seller_audit_logs")
    op.drop_table("seller_coupons")
    op.drop_table("seller_notifications")
    op.drop_column("product_variants", "cost_price")
    op.drop_column("products", "cost_price")
