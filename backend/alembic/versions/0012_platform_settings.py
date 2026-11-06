"""Add platform_settings table for administrator-configurable values.

Revision ID: 0012_platform_settings
Revises: 0011_admin_controls_audit
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0012_platform_settings"
down_revision: Union[str, Sequence[str], None] = "0011_admin_controls_audit"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "platform_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_by_admin_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["updated_by_admin_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_platform_settings_id", "platform_settings", ["id"])
    op.create_index("ix_platform_settings_key", "platform_settings", ["key"], unique=True)

    # Seed the seller reapplication cooldown setting
    op.execute(
        sa.text(
            "INSERT INTO platform_settings (key, value, description) VALUES "
            "('seller_reapplication_cooldown_days', '30', "
            "'Number of days after application rejection before a seller can submit a new reapplication. "
            "Valid range: 1 to 365 days.')"
        )
    )


def downgrade() -> None:
    op.drop_index("ix_platform_settings_key", table_name="platform_settings")
    op.drop_index("ix_platform_settings_id", table_name="platform_settings")
    op.drop_table("platform_settings")

