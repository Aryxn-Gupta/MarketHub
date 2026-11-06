"""Add PDP functional enhancements: variants, review votes, specifications, policies, inquiries

Revision ID: 0008_pdp_functional_enhancements
Revises: 0007_product_reviews
Create Date: 2026-11-03 11:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import inspect

# revision identifiers, used by Alembic (<= 32 characters).
revision: str = '0008_pdp_enhancements'
down_revision: Union[str, None] = '0007_product_reviews'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    # 1. Product Enhancements (specifications, images, cod, warranty, returns)
    if "products" in existing_tables:
        product_cols = [c["name"] for c in insp.get_columns("products")]
        if "specifications" not in product_cols:
            op.add_column("products", sa.Column("specifications", JSONB().with_variant(sa.JSON(), "sqlite"), nullable=True))
        if "images" not in product_cols:
            op.add_column("products", sa.Column("images", JSONB().with_variant(sa.JSON(), "sqlite"), nullable=True))
        if "is_cod_eligible" not in product_cols:
            op.add_column("products", sa.Column("is_cod_eligible", sa.Boolean(), server_default=sa.true(), nullable=False))
        if "is_returnable" not in product_cols:
            op.add_column("products", sa.Column("is_returnable", sa.Boolean(), server_default=sa.true(), nullable=False))
        if "return_window_days" not in product_cols:
            op.add_column("products", sa.Column("return_window_days", sa.Integer(), server_default="7", nullable=False))
        if "warranty_duration" not in product_cols:
            op.add_column("products", sa.Column("warranty_duration", sa.String(length=100), nullable=True))
        if "warranty_details" not in product_cols:
            op.add_column("products", sa.Column("warranty_details", sa.Text(), nullable=True))

    # 2. Product Variants table
    if "product_variants" not in existing_tables:
        op.create_table(
            "product_variants",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("sku", sa.String(length=100), unique=True, index=True, nullable=False),
            sa.Column("title", sa.String(length=150), nullable=False),
            sa.Column("attributes", JSONB().with_variant(sa.JSON(), "sqlite"), nullable=False, server_default="{}"),
            sa.Column("price", sa.Numeric(10, 2), nullable=False),
            sa.Column("stock_quantity", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    # 3. Product Review Votes table (Helpful voting)
    if "product_review_votes" not in existing_tables:
        op.create_table(
            "product_review_votes",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("review_id", sa.Integer(), sa.ForeignKey("product_reviews.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("review_id", "user_id", name="uq_review_user_vote"),
        )

    # 4. Product Reviews: Ensure unique constraint (product_id, user_id)
    if "product_reviews" in existing_tables:
        review_cols = [c["name"] for c in insp.get_columns("product_reviews")]
        if "updated_at" not in review_cols:
            op.add_column("product_reviews", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
        
        # Check existing unique constraints
        uq_constraints = [c["name"] for c in insp.get_unique_constraints("product_reviews")]
        if "uq_product_user_review" not in uq_constraints:
            op.create_unique_constraint("uq_product_user_review", "product_reviews", ["product_id", "user_id"])

    # 5. Support Queries: Add product_id, seller_id, is_public
    if "support_queries" in existing_tables:
        support_cols = [c["name"] for c in insp.get_columns("support_queries")]
        if "product_id" not in support_cols:
            op.add_column("support_queries", sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True))
        if "seller_id" not in support_cols:
            op.add_column("support_queries", sa.Column("seller_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True))
        if "is_public" not in support_cols:
            op.add_column("support_queries", sa.Column("is_public", sa.Boolean(), server_default=sa.false(), nullable=False))

    # 6. Support Query Replies: Add sender_role, sender_id
    if "support_query_replies" in existing_tables:
        reply_cols = [c["name"] for c in insp.get_columns("support_query_replies")]
        if "sender_role" not in reply_cols:
            op.add_column("support_query_replies", sa.Column("sender_role", sa.String(length=20), server_default="ADMIN", nullable=False))
        if "sender_id" not in reply_cols:
            op.add_column("support_query_replies", sa.Column("sender_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True))


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    if "product_review_votes" in existing_tables:
        op.drop_table("product_review_votes")

    if "product_variants" in existing_tables:
        op.drop_table("product_variants")

    if "product_reviews" in existing_tables:
        unique_constraints = {
            constraint["name"]
            for constraint in insp.get_unique_constraints("product_reviews")
            if constraint["name"]
        }
        if "uq_product_user_review" in unique_constraints:
            op.drop_constraint("uq_product_user_review", "product_reviews", type_="unique")
        review_columns = {column["name"] for column in insp.get_columns("product_reviews")}
        if "updated_at" in review_columns:
            op.drop_column("product_reviews", "updated_at")

    if "support_query_replies" in existing_tables:
        reply_columns = {column["name"] for column in insp.get_columns("support_query_replies")}
        reply_foreign_keys = insp.get_foreign_keys("support_query_replies")
        reply_indexes = {index["name"] for index in insp.get_indexes("support_query_replies")}
        if "sender_id" in reply_columns:
            for foreign_key in reply_foreign_keys:
                if "sender_id" in foreign_key.get("constrained_columns", []) and foreign_key.get("name"):
                    op.drop_constraint(foreign_key["name"], "support_query_replies", type_="foreignkey")
            if "ix_support_query_replies_sender_id" in reply_indexes:
                op.drop_index("ix_support_query_replies_sender_id", table_name="support_query_replies")
            op.drop_column("support_query_replies", "sender_id")
        if "sender_role" in reply_columns:
            op.drop_column("support_query_replies", "sender_role")

    if "support_queries" in existing_tables:
        support_columns = {column["name"] for column in insp.get_columns("support_queries")}
        support_foreign_keys = insp.get_foreign_keys("support_queries")
        support_indexes = {index["name"] for index in insp.get_indexes("support_queries")}
        for column_name in ("seller_id", "product_id"):
            if column_name in support_columns:
                for foreign_key in support_foreign_keys:
                    if column_name in foreign_key.get("constrained_columns", []) and foreign_key.get("name"):
                        op.drop_constraint(foreign_key["name"], "support_queries", type_="foreignkey")
                index_name = f"ix_support_queries_{column_name}"
                if index_name in support_indexes:
                    op.drop_index(index_name, table_name="support_queries")
                op.drop_column("support_queries", column_name)
        if "is_public" in support_columns:
            op.drop_column("support_queries", "is_public")

    if "products" in existing_tables:
        product_columns = {column["name"] for column in insp.get_columns("products")}
        for column_name in (
            "warranty_details",
            "warranty_duration",
            "return_window_days",
            "is_returnable",
            "is_cod_eligible",
            "images",
            "specifications",
        ):
            if column_name in product_columns:
                op.drop_column("products", column_name)
