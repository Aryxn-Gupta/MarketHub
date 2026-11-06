"""Use safe defaults for review verification and order payment state.

Revision ID: 0010_review_defaults
Revises: ada6ba64881e
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0010_review_defaults"
down_revision: Union[str, Sequence[str], None] = "ada6ba64881e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "product_reviews",
        "verified_purchase",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.false(),
    )
    op.alter_column(
        "orders",
        "payment_status",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        server_default="PENDING",
    )


def downgrade() -> None:
    op.alter_column(
        "orders",
        "payment_status",
        existing_type=sa.String(length=20),
        existing_nullable=False,
        server_default="PAID",
    )
    op.alter_column(
        "product_reviews",
        "verified_purchase",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.true(),
    )
