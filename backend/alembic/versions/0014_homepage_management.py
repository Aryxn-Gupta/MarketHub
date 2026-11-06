"""Create homepage_sections and homepage_section_items tables for admin homepage management.

Revision ID: 0014_homepage_management
Revises: 0013_seller_review_replies
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0014_homepage_management"
down_revision: Union[str, Sequence[str], None] = "0013_seller_review_replies"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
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


def downgrade() -> None:
    op.drop_table("homepage_section_items")
    op.drop_table("homepage_sections")

