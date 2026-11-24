"""Add admin deal management fields to seller_offers.

Revision ID: 0022_admin_deal_management
Revises: 0021_seller_offers
Create Date: 2026-11-23
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0022_admin_deal_management"
down_revision: Union[str, Sequence[str], None] = "0021_seller_offers"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("seller_offers", sa.Column("admin_action_reason", sa.String(length=500), nullable=True))
    op.add_column("seller_offers", sa.Column("paused_by_admin", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("seller_offers", sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("seller_offers", sa.Column("ended_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))


def downgrade() -> None:
    op.drop_column("seller_offers", "ended_by")
    op.drop_column("seller_offers", "ended_at")
    op.drop_column("seller_offers", "paused_by_admin")
    op.drop_column("seller_offers", "admin_action_reason")
