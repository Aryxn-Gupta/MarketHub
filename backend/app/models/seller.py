"""Boutique merchant models: notifications, coupons, and seller audit logs."""

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    Numeric,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Index,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.types import JSON
from sqlalchemy.orm import relationship
from app.db.session import Base


class SellerNotification(Base):
    """Persistent in-app notification for boutique merchants."""
    __tablename__ = "seller_notifications"

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(50), nullable=False, index=True)  # 'ORDER', 'STOCK', 'RETURN', 'INQUIRY', 'COUPON', 'SYSTEM'
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    link = Column(String(500), nullable=True)  # e.g. 'orders', 'inventory', 'returns', 'inquiries', 'coupons'
    is_read = Column(Boolean, nullable=False, default=False, server_default="false", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    seller = relationship("User")


class SellerCoupon(Base):
    """Boutique merchant discount coupons and promotional codes."""
    __tablename__ = "seller_coupons"

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(50), nullable=False, index=True)
    discount_type = Column(String(20), nullable=False)  # 'PERCENTAGE' or 'FIXED'
    discount_value = Column(Numeric(10, 2), nullable=False)
    min_order_value = Column(Numeric(10, 2), nullable=False, default=0.00)
    max_discount_amount = Column(Numeric(10, 2), nullable=True)  # Optional cap for percentage discounts
    usage_limit = Column(Integer, nullable=True)  # Max global redemptions
    used_count = Column(Integer, nullable=False, default=0)
    valid_from = Column(DateTime(timezone=True), nullable=True)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("seller_id", "code", name="uq_seller_coupon_code"),
        Index("ix_seller_coupons_lookup", "seller_id", "code", "is_active"),
    )

    seller = relationship("User")


class SellerAuditLog(Base):
    """Chronological, immutable audit trail of actions performed on a merchant store."""
    __tablename__ = "seller_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    seller_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    category = Column(String(50), nullable=False, index=True)  # 'PRODUCTS', 'INVENTORY', 'ORDERS', 'RETURNS_REFUNDS', 'PROFILE', 'DISCOUNTS', 'SECURITY'
    action = Column(String(100), nullable=False, index=True)  # e.g. 'PRODUCT_CREATED', 'STOCK_ADJUSTED', 'COUPON_CREATED', etc.
    entity_type = Column(String(50), nullable=True)  # 'product', 'order_item', 'coupon', 'profile'
    entity_id = Column(Integer, nullable=True, index=True)
    entity_name = Column(String(200), nullable=True)
    previous_values = Column(JSONB().with_variant(JSON, "sqlite"), nullable=True)
    new_values = Column(JSONB().with_variant(JSON, "sqlite"), nullable=True)
    status = Column(String(20), nullable=False, default="SUCCESS")
    reason = Column(String(500), nullable=True)
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    seller = relationship("User", foreign_keys=[seller_id])
    actor = relationship("User", foreign_keys=[actor_id])
