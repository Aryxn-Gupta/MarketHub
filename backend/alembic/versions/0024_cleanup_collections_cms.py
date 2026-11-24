"""Reversible cleanup migration removing dynamic collections and manual homepage CMS tables.

Revision ID: 0024_cleanup_collections_cms
Revises: 0023_dynamic_collections
Create Date: 2026-11-24
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0024_cleanup_collections_cms"
down_revision: Union[str, Sequence[str], None] = "0023_dynamic_collections"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Safely drop dynamic collections table and indexes if present
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if "collections" in tables:
        for idx in [
            "ix_collections_is_featured_on_home",
            "ix_collections_is_active",
            "ix_collections_slug",
            "ix_collections_id",
        ]:
            try:
                op.drop_index(idx, table_name="collections")
            except Exception:
                pass
        op.drop_table("collections")

    # 2. Safely drop manual homepage curation tables
    if "homepage_section_items" in tables:
        op.drop_table("homepage_section_items")

    if "homepage_sections" in tables:
        op.drop_table("homepage_sections")


def downgrade() -> None:
    bind = op.get_bind()
    json_col = postgresql.JSONB(astext_type=sa.Text()) if bind.dialect.name == "postgresql" else sa.JSON()

    # 1. Recreate homepage_sections
    op.create_table(
        "homepage_sections",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("section_key", sa.String(50), nullable=False, index=True),
        sa.Column("title", sa.String(100), nullable=False),
        sa.Column("subtitle", sa.String(255), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("mode", sa.String(20), nullable=False, server_default=sa.text("'MANUAL'")),
        sa.Column("max_items", sa.Integer(), nullable=False, server_default=sa.text("10")),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_by_admin_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.UniqueConstraint("section_key", "is_published", name="uq_homepage_section_key_published"),
    )

    # 2. Recreate homepage_section_items
    op.create_table(
        "homepage_section_items",
        sa.Column("id", sa.Integer(), primary_key=True, index=True),
        sa.Column("section_id", sa.Integer(), sa.ForeignKey("homepage_sections.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id", ondelete="CASCADE"), nullable=True, index=True),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("badge_text", sa.String(50), nullable=True),
        sa.Column("original_price", sa.Numeric(10, 2), nullable=True),
        sa.Column("deal_price", sa.Numeric(10, 2), nullable=True),
        sa.Column("discount_percentage", sa.Integer(), nullable=True),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # 3. Recreate collections
    op.create_table(
        "collections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("subtitle", sa.String(length=255), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("hero_image_url", sa.String(length=500), nullable=True),
        sa.Column("theme_color", sa.String(length=30), nullable=True, server_default="purple"),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_featured_on_home", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("min_product_threshold", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("rule_type", sa.String(length=30), nullable=False, server_default="HYBRID"),
        sa.Column("rule_config", json_col, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_collections_id"), "collections", ["id"], unique=False)
    op.create_index(op.f("ix_collections_slug"), "collections", ["slug"], unique=True)
    op.create_index(op.f("ix_collections_is_active"), "collections", ["is_active"], unique=False)
    op.create_index(op.f("ix_collections_is_featured_on_home"), "collections", ["is_featured_on_home"], unique=False)
