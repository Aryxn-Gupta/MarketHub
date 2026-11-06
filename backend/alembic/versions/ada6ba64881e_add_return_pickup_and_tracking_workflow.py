
"""add return pickup and tracking workflow

Revision ID: ada6ba64881e
Revises: 0009_multi_vendor
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ada6ba64881e"
down_revision: Union[str, Sequence[str], None] = "0009_multi_vendor"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add new request fields.
    # Existing requests will be marked as RETURN.
    op.add_column(
        "return_requests",
        sa.Column(
            "request_type",
            sa.String(length=20),
            nullable=False,
            server_default="RETURN",
        ),
    )

    # Remove the temporary database default after existing rows are populated.
    op.alter_column(
        "return_requests",
        "request_type",
        existing_type=sa.String(length=20),
        server_default=None,
    )

    op.add_column(
        "return_requests",
        sa.Column("requested_variant_id", sa.Integer(), nullable=True),
    )

    op.add_column(
        "return_requests",
        sa.Column(
            "price_difference_amount",
            sa.Numeric(precision=10, scale=2),
            nullable=True,
        ),
    )

    op.add_column(
        "return_requests",
        sa.Column(
            "price_difference_status",
            sa.String(length=20),
            nullable=True,
        ),
    )
    op.add_column(
        "return_requests",
        sa.Column("evidence_urls", sa.Text(), nullable=True),
    )
    op.add_column(
        "return_requests",
        sa.Column(
            "inventory_reserved",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column(
        "return_requests",
        "inventory_reserved",
        existing_type=sa.Boolean(),
        server_default=None,
    )
    op.add_column(
        "return_requests",
        sa.Column("inspection_passed", sa.Boolean(), nullable=True),
    )
    op.add_column(
        "return_requests",
        sa.Column("inspection_notes", sa.Text(), nullable=True),
    )
    op.add_column(
        "return_requests",
        sa.Column("replacement_carrier_name", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "return_requests",
        sa.Column("replacement_tracking_number", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "return_requests",
        sa.Column("replacement_tracking_url", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "return_requests",
        sa.Column("replacement_dispatched_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.alter_column(
        "return_requests",
        "status",
        existing_type=sa.VARCHAR(length=20),
        type_=sa.String(length=30),
        existing_nullable=False,
    )

    op.create_index(
        "ix_return_requests_requested_variant_id",
        "return_requests",
        ["requested_variant_id"],
        unique=False,
    )

    op.create_foreign_key(
        "fk_return_requests_requested_variant_id_product_variants",
        "return_requests",
        "product_variants",
        ["requested_variant_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 2. Pickup details.
    op.create_table(
        "return_pickups",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("return_request_id", sa.Integer(), nullable=False),
        sa.Column("pickup_mode", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("pickup_name", sa.String(length=100), nullable=True),
        sa.Column("pickup_phone", sa.String(length=20), nullable=True),
        sa.Column("pickup_address", sa.String(length=500), nullable=True),
        sa.Column("pickup_city", sa.String(length=100), nullable=True),
        sa.Column("pickup_state", sa.String(length=100), nullable=True),
        sa.Column("pickup_pincode", sa.String(length=20), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("picked_up_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("courier_name", sa.String(length=100), nullable=True),
        sa.Column("tracking_number", sa.String(length=100), nullable=True),
        sa.Column("tracking_url", sa.String(length=500), nullable=True),
        sa.Column("provider_order_id", sa.String(length=100), nullable=True),
        sa.Column("provider_shipment_id", sa.String(length=100), nullable=True),
        sa.Column("provider_awb", sa.String(length=100), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["return_request_id"],
            ["return_requests.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_return_pickups_id",
        "return_pickups",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_return_pickups_return_request_id",
        "return_pickups",
        ["return_request_id"],
        unique=True,
    )

    # 3. Pickup and return tracking history.
    op.create_table(
        "return_tracking_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("return_request_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=True,
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["return_request_id"],
            ["return_requests.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_return_tracking_events_id",
        "return_tracking_events",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_return_tracking_events_return_request_id",
        "return_tracking_events",
        ["return_request_id"],
        unique=False,
    )

    # 4. Tie one generated refund to each approved return/exchange request.
    op.add_column(
        "refund_requests",
        sa.Column("return_request_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_refund_requests_return_request_id_return_requests",
        "refund_requests",
        "return_requests",
        ["return_request_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "uq_refund_requests_return_request_id",
        "refund_requests",
        ["return_request_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "uq_refund_requests_return_request_id",
        table_name="refund_requests",
    )
    op.drop_constraint(
        "fk_refund_requests_return_request_id_return_requests",
        "refund_requests",
        type_="foreignkey",
    )
    op.drop_column("refund_requests", "return_request_id")

    # Remove tracking and pickup tables first.
    op.drop_index(
        "ix_return_tracking_events_return_request_id",
        table_name="return_tracking_events",
    )
    op.drop_index(
        "ix_return_tracking_events_id",
        table_name="return_tracking_events",
    )
    op.drop_table("return_tracking_events")

    op.drop_index(
        "ix_return_pickups_return_request_id",
        table_name="return_pickups",
    )
    op.drop_index(
        "ix_return_pickups_id",
        table_name="return_pickups",
    )
    op.drop_table("return_pickups")

    # Remove the requested variant foreign key and index.
    op.drop_constraint(
        "fk_return_requests_requested_variant_id_product_variants",
        "return_requests",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_return_requests_requested_variant_id",
        table_name="return_requests",
    )

    op.drop_column("return_requests", "price_difference_status")
    op.drop_column("return_requests", "price_difference_amount")
    op.drop_column("return_requests", "requested_variant_id")
    op.drop_column("return_requests", "request_type")
    op.drop_column("return_requests", "evidence_urls")
    op.drop_column("return_requests", "inventory_reserved")
    op.drop_column("return_requests", "inspection_passed")
    op.drop_column("return_requests", "inspection_notes")
    op.drop_column("return_requests", "replacement_carrier_name")
    op.drop_column("return_requests", "replacement_tracking_number")
    op.drop_column("return_requests", "replacement_tracking_url")
    op.drop_column("return_requests", "replacement_dispatched_at")

    op.alter_column(
        "return_requests",
        "status",
        existing_type=sa.String(length=30),
        type_=sa.VARCHAR(length=20),
        existing_nullable=False,
    )
