"""Complete removal of customer_queries table and related indexes/constraints

Revision ID: 0004_remove_customer_queries
Revises: 0003_customer_query_inquiries
Create Date: 2026-10-30 19:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = '0004_remove_customer_queries'
down_revision: Union[str, None] = '0003_customer_query_inquiries'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Drop customer_queries table and its associated indexes and constraints."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    if 'customer_queries' in existing_tables:
        op.drop_table('customer_queries')


def downgrade() -> None:
    """Recreate customer_queries table if downgraded."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    if 'customer_queries' not in existing_tables:
        op.create_table(
            'customer_queries',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('seller_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
            sa.Column('buyer_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
            sa.Column('product_id', sa.Integer(), sa.ForeignKey('products.id', ondelete='SET NULL'), nullable=True),
            sa.Column('order_id', sa.Integer(), sa.ForeignKey('orders.id'), nullable=True),
            sa.Column('customer_name', sa.String(length=100), nullable=False),
            sa.Column('customer_email', sa.String(length=255), nullable=False),
            sa.Column('subject', sa.String(length=200), nullable=False),
            sa.Column('message', sa.Text(), nullable=False),
            sa.Column('seller_reply', sa.Text(), nullable=True),
            sa.Column('status', sa.String(length=20), server_default='OPEN', nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column('replied_at', sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index('ix_customer_queries_id', 'customer_queries', ['id'])
        op.create_index('ix_customer_queries_seller_id', 'customer_queries', ['seller_id'])
        op.create_index('ix_customer_queries_buyer_id', 'customer_queries', ['buyer_id'])
        op.create_index('ix_customer_queries_product_id', 'customer_queries', ['product_id'])
        op.create_index('ix_customer_queries_order_id', 'customer_queries', ['order_id'])

