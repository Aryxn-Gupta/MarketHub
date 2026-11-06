"""Initial MarketHub baseline schema

Revision ID: 0001_baseline
Revises: 
Create Date: 2026-10-30 11:55:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = '0001_baseline'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create initial baseline tables if they do not already exist."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = set(insp.get_table_names())

    if "users" not in existing_tables:
        op.create_table(
            "users",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("hashed_password", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False, server_default="BUYER"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_users_id", "users", ["id"])
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if "categories" not in existing_tables:
        op.create_table(
            "categories",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=100), nullable=False, unique=True),
            sa.Column("slug", sa.String(length=100), nullable=False, unique=True),
            sa.Column("description", sa.String(length=255), nullable=True),
            sa.Column("image_url", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_categories_id", "categories", ["id"])

    if "products" not in existing_tables:
        op.create_table(
            "products",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id"), nullable=False),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("price", sa.Float(), nullable=False),
            sa.Column("sku", sa.String(length=100), nullable=True),
            sa.Column("image_url", sa.String(length=500), nullable=True),
            sa.Column("stock_quantity", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
            sa.Column("moderation_status", sa.String(length=20), nullable=False, server_default="APPROVED"),
            sa.Column("moderation_reason", sa.String(length=500), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_products_id", "products", ["id"])
        op.create_index("ix_products_seller_id", "products", ["seller_id"])
        op.create_index("ix_products_category_id", "products", ["category_id"])

    if "seller_applications" not in existing_tables:
        op.create_table(
            "seller_applications",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("shop_name", sa.String(length=100), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
            sa.Column("current_step", sa.Integer(), nullable=True, server_default="1"),
            sa.Column("rejection_reason", sa.Text(), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("approval_acknowledged_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reapplication_eligible_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("phone", sa.String(length=20), nullable=True),
            sa.Column("business_type", sa.String(length=50), nullable=True),
            sa.Column("gstin", sa.String(length=20), nullable=True),
            sa.Column("pan_number", sa.String(length=20), nullable=True),
            sa.Column("business_email", sa.String(length=255), nullable=True),
            sa.Column("business_phone", sa.String(length=20), nullable=True),
            sa.Column("business_address", sa.String(length=500), nullable=True),
            sa.Column("city", sa.String(length=100), nullable=True),
            sa.Column("state", sa.String(length=100), nullable=True),
            sa.Column("pincode", sa.String(length=20), nullable=True),
            sa.Column("country", sa.String(length=100), nullable=False, server_default="India"),
            sa.Column("pickup_address", sa.String(length=500), nullable=True),
            sa.Column("categories", sa.Text(), nullable=True),
            sa.Column("business_description", sa.Text(), nullable=True),
            sa.Column("notification_status", sa.String(length=20), nullable=False, server_default="PENDING"),
            sa.Column("notification_sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("notification_error", sa.Text(), nullable=True),
            sa.Column("notification_type", sa.String(length=20), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_seller_applications_id", "seller_applications", ["id"])
        op.create_index("ix_seller_applications_user_id", "seller_applications", ["user_id"])

    if "inventory_adjustments" not in existing_tables:
        op.create_table(
            "inventory_adjustments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
            sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("change_quantity", sa.Integer(), nullable=False),
            sa.Column("previous_stock", sa.Integer(), nullable=False),
            sa.Column("new_stock", sa.Integer(), nullable=False),
            sa.Column("reason", sa.String(length=100), nullable=False),
            sa.Column("notes", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_inventory_adjustments_id", "inventory_adjustments", ["id"])
        op.create_index("ix_inventory_adjustments_product_id", "inventory_adjustments", ["product_id"])

    if "orders" not in existing_tables:
        op.create_table(
            "orders",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("buyer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("customer_name", sa.String(length=100), nullable=False),
            sa.Column("customer_email", sa.String(length=255), nullable=False),
            sa.Column("shipping_address", sa.String(length=500), nullable=False),
            sa.Column("total_amount", sa.Float(), nullable=False),
            sa.Column("payment_status", sa.String(length=20), nullable=False, server_default="PAID"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_orders_id", "orders", ["id"])
        op.create_index("ix_orders_buyer_id", "orders", ["buyer_id"])

    if "order_items" not in existing_tables:
        op.create_table(
            "order_items",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=False),
            sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("price_at_purchase", sa.Float(), nullable=False),
            sa.Column("fulfillment_status", sa.String(length=20), nullable=False, server_default="PROCESSING"),
            sa.Column("tracking_number", sa.String(length=100), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_order_items_id", "order_items", ["id"])
        op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
        op.create_index("ix_order_items_product_id", "order_items", ["product_id"])
        op.create_index("ix_order_items_seller_id", "order_items", ["seller_id"])

    if "customer_queries" not in existing_tables:
        op.create_table(
            "customer_queries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("buyer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id"), nullable=True),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=True),
            sa.Column("customer_name", sa.String(length=100), nullable=False),
            sa.Column("customer_email", sa.String(length=255), nullable=False),
            sa.Column("subject", sa.String(length=200), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("seller_reply", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="OPEN"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_customer_queries_id", "customer_queries", ["id"])
        op.create_index("ix_customer_queries_seller_id", "customer_queries", ["seller_id"])
        op.create_index("ix_customer_queries_buyer_id", "customer_queries", ["buyer_id"])

    if "return_requests" not in existing_tables:
        op.create_table(
            "return_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_item_id", sa.Integer(), sa.ForeignKey("order_items.id"), nullable=False),
            sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("buyer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("reason", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
            sa.Column("seller_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_return_requests_id", "return_requests", ["id"])

    if "refund_requests" not in existing_tables:
        op.create_table(
            "refund_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_item_id", sa.Integer(), sa.ForeignKey("order_items.id"), nullable=False),
            sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("buyer_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("amount", sa.Float(), nullable=False),
            sa.Column("reason", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="REQUESTED"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_refund_requests_id", "refund_requests", ["id"])

    if "support_queries" not in existing_tables:
        op.create_table(
            "support_queries",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("name", sa.String(length=100), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("subject", sa.String(length=200), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="OPEN"),
            sa.Column("admin_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_support_queries_id", "support_queries", ["id"])

    if "support_query_replies" not in existing_tables:
        op.create_table(
            "support_query_replies",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("query_id", sa.Integer(), sa.ForeignKey("support_queries.id", ondelete="CASCADE"), nullable=False),
            sa.Column("admin_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("email_sent", sa.Boolean(), nullable=False, server_default="false"),
            sa.Column("delivery_status", sa.String(length=50), nullable=False, server_default="SAVED_TO_HISTORY"),
            sa.Column("delivery_error", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_support_query_replies_id", "support_query_replies", ["id"])


def downgrade() -> None:
    """Drop baseline tables."""
    for table_name in [
        "support_query_replies",
        "support_queries",
        "refund_requests",
        "return_requests",
        "customer_queries",
        "order_items",
        "orders",
        "inventory_adjustments",
        "products",
        "categories",
        "seller_applications",
        "users",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table_name} CASCADE;")

