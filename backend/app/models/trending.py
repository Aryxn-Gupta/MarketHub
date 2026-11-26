"""MarketHub Phase 3 Trending Now Cache Models.

Stores precomputed, multi-signal trending product rankings with
explainable trend classifications, demand growth metrics, confidence
intervals, and seasonal/external trend attribution.
"""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.db.session import Base


class TrendingNowCache(Base):
    """Precomputed ranking cache for the Phase 3 Trending Now engine.
    
    Classifications supported:
    - TRENDING_NOW: Verified internal demand, high volume, and sufficient confidence.
    - EMERGING_TREND: Accelerating customer interest or external trend match with developing volume.
    - SEASONAL_CONTEXT: Seasonal / calendar relevance with baseline demand evidence.
    """

    __tablename__ = "trending_now_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rank = Column(Integer, nullable=False)
    score = Column(Numeric(8, 4), nullable=False, default=0.0)
    classification = Column(String(32), nullable=False, default="TRENDING_NOW", index=True)
    demand_score = Column(Numeric(8, 4), nullable=False, default=0.0)
    growth_rate = Column(Numeric(8, 4), nullable=False, default=0.0)
    confidence = Column(Numeric(8, 4), nullable=False, default=0.0)
    external_relevance = Column(Numeric(8, 4), nullable=False, default=0.0)
    seasonal_relevance = Column(Numeric(8, 4), nullable=False, default=0.0)
    trend_reason = Column(Text, nullable=True)
    metrics_json = Column(Text, nullable=True)
    version = Column(Integer, nullable=False, default=1, index=True)
    calculation_timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    is_active = Column(Boolean, nullable=False, default=True)

    product = relationship("Product", foreign_keys=[product_id])

    __table_args__ = (
        UniqueConstraint("version", "product_id", name="uq_trending_now_version_product"),
        UniqueConstraint("version", "rank", name="uq_trending_now_version_rank"),
        Index("ix_trending_now_version_rank", "version", "rank"),
        Index("ix_trending_now_classification", "classification"),
    )
