"""MarketHub Demand Telemetry Database Models.

Stores append-only market-level demand signals and search interactions.
Strictly privacy-preserving: stores NO buyer IDs, NO personal profiles,
NO raw IPs, and NO raw User-Agent headers.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import relationship

from app.db.session import Base


class ProductDemandEvent(Base):
    """Append-only market-level product demand event.
    
    Supported event types:
    - PRODUCT_VIEW
    - PRODUCT_IMPRESSION
    - PRODUCT_CLICK
    - CART_ADD
    - CART_REMOVE
    - WISHLIST_ADD
    - WISHLIST_REMOVE
    
    Supported sources:
    - PDP
    - SEARCH
    - HOMEPAGE
    - CATEGORY
    - CART
    - WISHLIST
    """

    __tablename__ = "product_demand_events"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    product_id = Column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type = Column(String(32), nullable=False)
    source = Column(String(32), nullable=False)
    anonymous_session_id = Column(String(64), nullable=False)
    idempotency_key = Column(String(128), nullable=False, unique=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationship to Product
    product = relationship("Product", foreign_keys=[product_id])

    __table_args__ = (
        Index(
            "ix_product_demand_events_prod_type_date",
            "product_id",
            "event_type",
            "created_at",
        ),
        Index(
            "ix_product_demand_events_created_at",
            "created_at",
        ),
        Index(
            "ix_product_demand_events_session",
            "anonymous_session_id",
        ),
    )


class SearchDemandEvent(Base):
    """Append-only market-level search demand event.
    
    Stores normalized search queries, result counts, and zero-result indicators.
    Sanitized to prevent PII leakage.
    """

    __tablename__ = "search_demand_events"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    query = Column(String(255), nullable=False)
    result_count = Column(Integer, nullable=False, default=0)
    is_zero_result = Column(Boolean, nullable=False, default=False)
    source = Column(String(32), nullable=False, default="SEARCH")
    anonymous_session_id = Column(String(64), nullable=False)
    idempotency_key = Column(String(128), nullable=False, unique=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "ix_search_demand_events_query",
            "query",
        ),
        Index(
            "ix_search_demand_events_zero_result",
            "is_zero_result",
        ),
        Index(
            "ix_search_demand_events_created_at",
            "created_at",
        ),
    )
