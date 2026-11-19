"""Add google_sub and profile_picture_url to users and make hashed_password nullable.

Revision ID: 0015_add_google_oauth_fields
Revises: 0014_homepage_management
Create Date: 2026-11-14
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "0015_add_google_oauth_fields"
down_revision: Union[str, Sequence[str], None] = "0014_homepage_management"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Allow nullable hashed_password for Google OAuth accounts
    op.alter_column(
        "users",
        "hashed_password",
        existing_type=sa.String(length=255),
        nullable=True,
    )

    # 2. Add google_sub unique identifier
    op.add_column(
        "users",
        sa.Column("google_sub", sa.String(length=255), nullable=True),
    )
    op.create_index(
        op.f("ix_users_google_sub"),
        "users",
        ["google_sub"],
        unique=True,
    )

    # 3. Add profile_picture_url
    op.add_column(
        "users",
        sa.Column("profile_picture_url", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    # 1. Remove profile_picture_url
    op.drop_column("users", "profile_picture_url")

    # 2. Remove google_sub and index
    op.drop_index(op.f("ix_users_google_sub"), table_name="users")
    op.drop_column("users", "google_sub")

    # 3. Set placeholder for any users without a hashed_password before enforcing non-nullable
    op.execute(
        "UPDATE users SET hashed_password = 'UNUSABLE_PASSWORD_GOOGLE_OAUTH' WHERE hashed_password IS NULL"
    )
    op.alter_column(
        "users",
        "hashed_password",
        existing_type=sa.String(length=255),
        nullable=False,
    )
