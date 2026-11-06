"""Create product_reviews table for customer product reviews and ratings

Revision ID: 0007_product_reviews
Revises: 0006_product_embeddings
Create Date: 2026-11-02 19:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic (<= 32 characters).
revision: str = '0007_product_reviews'
down_revision: Union[str, None] = '0006_product_embeddings'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    if "product_reviews" not in insp.get_table_names():
        op.create_table(
            "product_reviews",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True),
            sa.Column("user_name", sa.String(length=100), nullable=False),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("comment", sa.Text(), nullable=False),
            sa.Column("verified_purchase", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("helpful_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    if "product_reviews" in insp.get_table_names():
        op.drop_table("product_reviews")

