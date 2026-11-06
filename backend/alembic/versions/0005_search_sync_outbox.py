"""Create persistent search_sync_outbox table for transactional search synchronization

Revision ID: 0005_search_sync_outbox
Revises: 0004_remove_customer_queries
Create Date: 2026-10-31 13:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

# revision identifiers, used by Alembic (<= 32 characters).
revision: str = '0005_search_sync_outbox'
down_revision: Union[str, None] = '0004_remove_customer_queries'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create persistent search_sync_outbox table and polling indexes."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    if 'search_sync_outbox' not in existing_tables:
        op.create_table(
            'search_sync_outbox',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('job_id', sa.String(length=64), nullable=False),
            sa.Column('action', sa.String(length=50), nullable=False),
            sa.Column('entity_id', sa.Integer(), nullable=True),
            sa.Column('status', sa.String(length=20), server_default='PENDING', nullable=False),
            sa.Column('retry_count', sa.Integer(), server_default='0', nullable=False),
            sa.Column('max_retries', sa.Integer(), server_default='5', nullable=False),
            sa.Column('last_error', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column('next_retry_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column('locked_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        )

        op.create_index('ix_search_sync_outbox_id', 'search_sync_outbox', ['id'])
        op.create_index('ix_search_sync_outbox_job_id', 'search_sync_outbox', ['job_id'], unique=True)
        op.create_index('ix_search_sync_outbox_action', 'search_sync_outbox', ['action'])
        op.create_index('ix_search_sync_outbox_entity_id', 'search_sync_outbox', ['entity_id'])
        op.create_index('ix_search_sync_outbox_status', 'search_sync_outbox', ['status'])
        op.create_index('ix_search_sync_outbox_created_at', 'search_sync_outbox', ['created_at'])
        op.create_index('ix_search_sync_outbox_next_retry_at', 'search_sync_outbox', ['next_retry_at'])
        op.create_index('ix_search_sync_outbox_poll', 'search_sync_outbox', ['status', 'next_retry_at'])


def downgrade() -> None:
    """Drop search_sync_outbox table and associated indexes."""
    bind = op.get_bind()
    insp = inspect(bind)
    existing_tables = insp.get_table_names()

    if 'search_sync_outbox' in existing_tables:
        op.drop_table('search_sync_outbox')

