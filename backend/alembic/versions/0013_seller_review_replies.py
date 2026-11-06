"""Add seller response columns to product_reviews table.

Revision ID: 0013_seller_review_replies
Revises: 0012_platform_settings
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0013_seller_review_replies"
down_revision: Union[str, Sequence[str], None] = "0012_platform_settings"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("product_reviews", sa.Column("seller_response", sa.Text(), nullable=True))
    op.add_column("product_reviews", sa.Column("seller_response_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("product_reviews", "seller_response_at")
    op.drop_column("product_reviews", "seller_response")

