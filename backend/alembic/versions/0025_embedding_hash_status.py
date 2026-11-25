"""Add content_hash and status columns to product_embeddings

Revision ID: 0025_embedding_hash_status
Revises: 0024_cleanup_collections_cms
Create Date: 2026-11-25
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "0025_embedding_hash_status"
down_revision: Union[str, Sequence[str], None] = "0024_cleanup_collections_cms"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()

    if "product_embeddings" in tables:
        columns = [c["name"] for c in insp.get_columns("product_embeddings")]

        if "content_hash" not in columns:
            op.add_column(
                "product_embeddings",
                sa.Column("content_hash", sa.String(length=64), nullable=True),
            )
            op.create_index(
                "ix_product_embeddings_content_hash",
                "product_embeddings",
                ["content_hash"],
            )

        if "status" not in columns:
            op.add_column(
                "product_embeddings",
                sa.Column(
                    "status",
                    sa.String(length=20),
                    nullable=True,
                    server_default="COMPLETED",
                ),
            )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()

    if "product_embeddings" in tables:
        columns = [c["name"] for c in insp.get_columns("product_embeddings")]

        if "content_hash" in columns:
            op.drop_index("ix_product_embeddings_content_hash", table_name="product_embeddings")
            op.drop_column("product_embeddings", "content_hash")

        if "status" in columns:
            op.drop_column("product_embeddings", "status")
