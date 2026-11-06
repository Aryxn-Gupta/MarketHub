"""0009_multi_vendor_marketplace

Revision ID: 0009_multi_vendor
Revises: 0008_pdp_enhancements
Create Date: 2026-11-03 12:10:00.000000

Adds:
- user_addresses table for multi-address management
- carts and cart_items tables for authenticated persistent shopping cart
- wishlists and wishlist_items tables for authenticated persistent wishlist
- seller_applications logo_url and banner_url columns for boutique storefronts
- orders enhancements: order_number, status, payment_method, subtotal, shipping_fee, discount_amount, shipping_phone, shipping_city, shipping_state, shipping_pincode
- order_items enhancements: variant_id, product_name_snapshot, variant_title_snapshot, sku_snapshot, subtotal, carrier_name, shipped_at, delivered_at, cancellation_reason
- inventory_adjustments enhancement: variant_id
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0009_multi_vendor'
down_revision: Union[str, None] = '0008_pdp_enhancements'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. user_addresses Table
    op.create_table(
        'user_addresses',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('full_name', sa.String(length=100), nullable=False),
        sa.Column('phone', sa.String(length=20), nullable=False),
        sa.Column('street_address', sa.String(length=255), nullable=False),
        sa.Column('apartment', sa.String(length=100), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=False),
        sa.Column('state', sa.String(length=100), nullable=False),
        sa.Column('pincode', sa.String(length=10), nullable=False),
        sa.Column('country', sa.String(length=100), nullable=False, server_default='India'),
        sa.Column('is_default', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('address_type', sa.String(length=20), nullable=False, server_default='HOME'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_user_addresses_id'), 'user_addresses', ['id'], unique=False)
    op.create_index(op.f('ix_user_addresses_user_id'), 'user_addresses', ['user_id'], unique=False)

    # 2. carts Table
    op.create_table(
        'carts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_user_cart')
    )
    op.create_index(op.f('ix_carts_id'), 'carts', ['id'], unique=False)

    # 3. cart_items Table
    op.create_table(
        'cart_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('cart_id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('variant_id', sa.Integer(), nullable=True),
        sa.Column('quantity', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['cart_id'], ['carts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['variant_id'], ['product_variants.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_cart_items_id'), 'cart_items', ['id'], unique=False)
    op.create_index(op.f('ix_cart_items_cart_id'), 'cart_items', ['cart_id'], unique=False)
    op.create_index(op.f('ix_cart_items_product_id'), 'cart_items', ['product_id'], unique=False)

    # 4. wishlists Table
    op.create_table(
        'wishlists',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_user_wishlist')
    )
    op.create_index(op.f('ix_wishlists_id'), 'wishlists', ['id'], unique=False)

    # 5. wishlist_items Table
    op.create_table(
        'wishlist_items',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('wishlist_id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['wishlist_id'], ['wishlists.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('wishlist_id', 'product_id', name='uq_wishlist_product')
    )
    op.create_index(op.f('ix_wishlist_items_id'), 'wishlist_items', ['id'], unique=False)
    op.create_index(op.f('ix_wishlist_items_wishlist_id'), 'wishlist_items', ['wishlist_id'], unique=False)

    # 6. seller_applications Extensions (logo_url, banner_url)
    op.add_column('seller_applications', sa.Column('logo_url', sa.String(length=500), nullable=True))
    op.add_column('seller_applications', sa.Column('banner_url', sa.String(length=500), nullable=True))

    # 7. orders Extensions
    op.add_column('orders', sa.Column('order_number', sa.String(length=50), nullable=True))
    op.add_column('orders', sa.Column('status', sa.String(length=30), nullable=False, server_default='CONFIRMED'))
    op.add_column('orders', sa.Column('payment_method', sa.String(length=30), nullable=False, server_default='COD'))
    op.add_column('orders', sa.Column('subtotal', sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column('orders', sa.Column('shipping_fee', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0.00'))
    op.add_column('orders', sa.Column('discount_amount', sa.Numeric(precision=10, scale=2), nullable=False, server_default='0.00'))
    op.add_column('orders', sa.Column('shipping_phone', sa.String(length=20), nullable=True))
    op.add_column('orders', sa.Column('shipping_city', sa.String(length=100), nullable=True))
    op.add_column('orders', sa.Column('shipping_state', sa.String(length=100), nullable=True))
    op.add_column('orders', sa.Column('shipping_pincode', sa.String(length=10), nullable=True))
    op.create_index(op.f('ix_orders_order_number'), 'orders', ['order_number'], unique=True)

    # Backfill order_number for existing orders
    op.execute("UPDATE orders SET order_number = 'MH-ORD-' || id WHERE order_number IS NULL;")

    # 8. order_items Extensions
    op.add_column('order_items', sa.Column('variant_id', sa.Integer(), nullable=True))
    op.add_column('order_items', sa.Column('product_name_snapshot', sa.String(length=200), nullable=True))
    op.add_column('order_items', sa.Column('variant_title_snapshot', sa.String(length=150), nullable=True))
    op.add_column('order_items', sa.Column('sku_snapshot', sa.String(length=100), nullable=True))
    op.add_column('order_items', sa.Column('subtotal', sa.Numeric(precision=10, scale=2), nullable=True))
    op.add_column('order_items', sa.Column('carrier_name', sa.String(length=100), nullable=True))
    op.add_column('order_items', sa.Column('shipped_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('order_items', sa.Column('delivered_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('order_items', sa.Column('cancellation_reason', sa.String(length=255), nullable=True))
    op.create_foreign_key('fk_order_items_variant_id', 'order_items', 'product_variants', ['variant_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_order_items_variant_id'), 'order_items', ['variant_id'], unique=False)

    # 9. inventory_adjustments Extensions
    op.add_column('inventory_adjustments', sa.Column('variant_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_inventory_adjustments_variant_id', 'inventory_adjustments', 'product_variants', ['variant_id'], ['id'], ondelete='SET NULL')
    op.create_index(op.f('ix_inventory_adjustments_variant_id'), 'inventory_adjustments', ['variant_id'], unique=False)


def downgrade() -> None:
    # 9. inventory_adjustments
    op.drop_constraint('fk_inventory_adjustments_variant_id', 'inventory_adjustments', type_='foreignkey')
    op.drop_index(op.f('ix_inventory_adjustments_variant_id'), table_name='inventory_adjustments')
    op.drop_column('inventory_adjustments', 'variant_id')

    # 8. order_items
    op.drop_constraint('fk_order_items_variant_id', 'order_items', type_='foreignkey')
    op.drop_index(op.f('ix_order_items_variant_id'), table_name='order_items')
    op.drop_column('order_items', 'cancellation_reason')
    op.drop_column('order_items', 'delivered_at')
    op.drop_column('order_items', 'shipped_at')
    op.drop_column('order_items', 'carrier_name')
    op.drop_column('order_items', 'subtotal')
    op.drop_column('order_items', 'sku_snapshot')
    op.drop_column('order_items', 'variant_title_snapshot')
    op.drop_column('order_items', 'product_name_snapshot')
    op.drop_column('order_items', 'variant_id')

    # 7. orders
    op.drop_index(op.f('ix_orders_order_number'), table_name='orders')
    op.drop_column('orders', 'shipping_pincode')
    op.drop_column('orders', 'shipping_state')
    op.drop_column('orders', 'shipping_city')
    op.drop_column('orders', 'shipping_phone')
    op.drop_column('orders', 'discount_amount')
    op.drop_column('orders', 'shipping_fee')
    op.drop_column('orders', 'subtotal')
    op.drop_column('orders', 'payment_method')
    op.drop_column('orders', 'status')
    op.drop_column('orders', 'order_number')

    # 6. seller_applications
    op.drop_column('seller_applications', 'banner_url')
    op.drop_column('seller_applications', 'logo_url')

    # 5. wishlist_items
    op.drop_index(op.f('ix_wishlist_items_wishlist_id'), table_name='wishlist_items')
    op.drop_index(op.f('ix_wishlist_items_id'), table_name='wishlist_items')
    op.drop_table('wishlist_items')

    # 4. wishlists
    op.drop_index(op.f('ix_wishlists_id'), table_name='wishlists')
    op.drop_table('wishlists')

    # 3. cart_items
    op.drop_index(op.f('ix_cart_items_product_id'), table_name='cart_items')
    op.drop_index(op.f('ix_cart_items_cart_id'), table_name='cart_items')
    op.drop_index(op.f('ix_cart_items_id'), table_name='cart_items')
    op.drop_table('cart_items')

    # 2. carts
    op.drop_index(op.f('ix_carts_id'), table_name='carts')
    op.drop_table('carts')

    # 1. user_addresses
    op.drop_index(op.f('ix_user_addresses_user_id'), table_name='user_addresses')
    op.drop_index(op.f('ix_user_addresses_id'), table_name='user_addresses')
    op.drop_table('user_addresses')

