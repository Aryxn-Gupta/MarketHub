"""Admin-controlled dynamic homepage section and item models."""

from sqlalchemy import (
    Column,
    Integer,
    String,
    Numeric,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship
from app.db.session import Base


class HomepageSection(Base):
    """Admin-configurable homepage section for draft and published storefront states."""
    __tablename__ = "homepage_sections"

    id = Column(Integer, primary_key=True, index=True)
    section_key = Column(String(50), nullable=False, index=True)
    title = Column(String(100), nullable=False)
    subtitle = Column(String(255), nullable=True)
    is_enabled = Column(Boolean, nullable=False, default=True)
    display_order = Column(Integer, nullable=False, default=0)
    mode = Column(String(20), nullable=False, default="MANUAL")
    max_items = Column(Integer, nullable=False, default=10)
    is_published = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    updated_by_admin_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    items = relationship(
        "HomepageSectionItem",
        back_populates="section",
        cascade="all, delete-orphan",
        order_by="HomepageSectionItem.display_order.asc()",
    )
    updated_by_admin = relationship("User")

    __table_args__ = (
        UniqueConstraint("section_key", "is_published", name="uq_homepage_section_key_published"),
    )


class HomepageSectionItem(Base):
    """Curated product or category item belonging to a homepage section."""
    __tablename__ = "homepage_section_items"

    id = Column(Integer, primary_key=True, index=True)
    section_id = Column(Integer, ForeignKey("homepage_sections.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=True, index=True)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=True, index=True)
    display_order = Column(Integer, nullable=False, default=0)
    badge_text = Column(String(50), nullable=True)
    original_price = Column(Numeric(10, 2), nullable=True)
    deal_price = Column(Numeric(10, 2), nullable=True)
    discount_percentage = Column(Integer, nullable=True)
    start_date = Column(DateTime(timezone=True), nullable=True)
    end_date = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    section = relationship("HomepageSection", back_populates="items")
    product = relationship("Product")
    category = relationship("Category")
