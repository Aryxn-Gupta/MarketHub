"""Create product_embeddings table for dense vector semantic search

Revision ID: 0006_product_embeddings
Revises: 0005_search_sync_outbox
Create Date: 2026-11-02 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic (<= 32 characters).
revision: str = '0006_product_embeddings'
down_revision: Union[str, None] = '0005_search_sync_outbox'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create product_embeddings table and indexes for semantic vector search."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    if 'product_embeddings' not in existing_tables:
        op.create_table(
            'product_embeddings',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column(
                'product_id',
                sa.Integer(),
                sa.ForeignKey('products.id', ondelete='CASCADE'),
                nullable=False,
            ),
            sa.Column('embedding', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
            sa.Column('dimensions', sa.Integer(), nullable=False),
            sa.Column('model_name', sa.String(length=100), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

        op.create_index('ix_product_embeddings_id', 'product_embeddings', ['id'])
        op.create_index('ix_product_embeddings_product_id', 'product_embeddings', ['product_id'], unique=True)
        op.create_index('ix_product_embeddings_created_at', 'product_embeddings', ['created_at'])


def downgrade() -> None:
    """Drop product_embeddings table and associated indexes."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    if 'product_embeddings' not in existing_tables:
        return

    op.drop_table('product_embeddings')

