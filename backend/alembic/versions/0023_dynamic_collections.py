"""Add dynamic collections table and indexes.

Revision ID: 0023_dynamic_collections
Revises: 0022_admin_deal_management
Create Date: 2026-11-23
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0023_dynamic_collections"
down_revision: Union[str, Sequence[str], None] = "0022_admin_deal_management"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Handle JSONB for postgres, JSON for others
    json_col = postgresql.JSONB(astext_type=sa.Text()) if op.get_bind().dialect.name == "postgresql" else sa.JSON()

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


def downgrade() -> None:
    op.drop_index(op.f("ix_collections_is_featured_on_home"), table_name="collections")
    op.drop_index(op.f("ix_collections_is_active"), table_name="collections")
    op.drop_index(op.f("ix_collections_slug"), table_name="collections")
    op.drop_index(op.f("ix_collections_id"), table_name="collections")
    op.drop_table("collections")
