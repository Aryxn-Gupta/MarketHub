"""Phase 1 critical fixes: numeric currency precision, ondelete set null for customer queries, and persistent revoked tokens

Revision ID: 0002_phase1
Revises: 0001_baseline
Create Date: 2026-10-30 11:58:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic.
revision: str = '0002_phase1'
down_revision: Union[str, None] = '0001_baseline'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply Phase 1 database stability and precision improvements."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = set(insp.get_table_names())

    # 1. Currency Precision: Convert monetary columns to NUMERIC(10, 2)
    # products.price
    op.alter_column(
        'products',
        'price',
        type_=sa.Numeric(10, 2),
        postgresql_using='price::numeric(10, 2)',
        existing_type=sa.Float(),
        nullable=False,
    )

    # orders.total_amount
    op.alter_column(
        'orders',
        'total_amount',
        type_=sa.Numeric(10, 2),
        postgresql_using='total_amount::numeric(10, 2)',
        existing_type=sa.Float(),
        nullable=False,
    )

    # order_items.price_at_purchase
    op.alter_column(
        'order_items',
        'price_at_purchase',
        type_=sa.Numeric(10, 2),
        postgresql_using='price_at_purchase::numeric(10, 2)',
        existing_type=sa.Float(),
        nullable=False,
    )

    # refund_requests.amount
    op.alter_column(
        'refund_requests',
        'amount',
        type_=sa.Numeric(10, 2),
        postgresql_using='amount::numeric(10, 2)',
        existing_type=sa.Float(),
        nullable=False,
    )

    # 2. Product Deletion Foreign Key Bug Fix:
    # Update customer_queries.product_id foreign key constraint to ON DELETE SET NULL
    customer_queries_fks = insp.get_foreign_keys('customer_queries')
    prod_fk_name = 'customer_queries_product_id_fkey'
    for fk in customer_queries_fks:
        if fk['constrained_columns'] == ['product_id']:
            prod_fk_name = fk['name'] or 'customer_queries_product_id_fkey'
            break

    try:
        op.drop_constraint(prod_fk_name, 'customer_queries', type_='foreignkey')
    except Exception:
        pass

    op.create_foreign_key(
        'customer_queries_product_id_fkey',
        'customer_queries',
        'products',
        ['product_id'],
        ['id'],
        ondelete='SET NULL',
    )

    # 3. Persistent Token Revocation table
    if 'revoked_tokens' not in existing_tables:
        op.create_table(
            'revoked_tokens',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('jti', sa.String(length=64), nullable=True),
            sa.Column('token_hash', sa.String(length=64), nullable=False),
            sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index('ix_revoked_tokens_id', 'revoked_tokens', ['id'])
        op.create_index('ix_revoked_tokens_jti', 'revoked_tokens', ['jti'], unique=True)
        op.create_index('ix_revoked_tokens_token_hash', 'revoked_tokens', ['token_hash'], unique=True)
        op.create_index('ix_revoked_tokens_expires_at', 'revoked_tokens', ['expires_at'])


def downgrade() -> None:
    """Revert Phase 1 database improvements."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = set(insp.get_table_names())

    # 1. Drop revoked_tokens table
    if 'revoked_tokens' in existing_tables:
        op.drop_table('revoked_tokens')

    # 2. Revert foreign key on customer_queries
    try:
        op.drop_constraint('customer_queries_product_id_fkey', 'customer_queries', type_='foreignkey')
    except Exception:
        pass

    op.create_foreign_key(
        'customer_queries_product_id_fkey',
        'customer_queries',
        'products',
        ['product_id'],
        ['id'],
    )

    # 3. Revert monetary columns back to Float / Double Precision
    op.alter_column(
        'refund_requests',
        'amount',
        type_=sa.Float(),
        postgresql_using='amount::double precision',
        existing_type=sa.Numeric(10, 2),
        nullable=False,
    )

    op.alter_column(
        'order_items',
        'price_at_purchase',
        type_=sa.Float(),
        postgresql_using='price_at_purchase::double precision',
        existing_type=sa.Numeric(10, 2),
        nullable=False,
    )

    op.alter_column(
        'orders',
        'total_amount',
        type_=sa.Float(),
        postgresql_using='total_amount::double precision',
        existing_type=sa.Numeric(10, 2),
        nullable=False,
    )

    op.alter_column(
        'products',
        'price',
        type_=sa.Float(),
        postgresql_using='price::double precision',
        existing_type=sa.Numeric(10, 2),
        nullable=False,
    )

