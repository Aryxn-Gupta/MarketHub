"""Allow guest product inquiries by making customer_queries.buyer_id nullable and adding updated_at timestamp

Revision ID: 0003_customer_query_inquiries
Revises: 0002_phase1
Create Date: 2026-10-30 17:39:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = '0003_customer_query_inquiries'
down_revision: Union[str, None] = '0002_phase1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Allow guest customer queries and add audit timestamp."""
    bind = op.get_bind()
    insp = inspect(bind)

    columns = {c['name']: c for c in insp.get_columns('customer_queries')}

    # 1. Make buyer_id nullable for guest inquiries (while preserving existing buyer references)
    if 'buyer_id' in columns and not columns['buyer_id']['nullable']:
        op.alter_column(
            'customer_queries',
            'buyer_id',
            existing_type=sa.Integer(),
            nullable=True,
        )

    # 2. Add updated_at timestamp column if not already present
    if 'updated_at' not in columns:
        op.add_column(
            'customer_queries',
            sa.Column(
                'updated_at',
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=True,
            ),
        )


def downgrade() -> None:
    """Revert guest query changes."""
    bind = op.get_bind()
    insp = inspect(bind)
    columns = {c['name']: c for c in insp.get_columns('customer_queries')}

    if 'updated_at' in columns:
        op.drop_column('customer_queries', 'updated_at')

    if 'buyer_id' in columns and columns['buyer_id']['nullable']:
        op.alter_column(
            'customer_queries',
            'buyer_id',
            existing_type=sa.Integer(),
            nullable=False,
        )

